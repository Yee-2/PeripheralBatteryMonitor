"""Local battery history persistence, pruning, drain analytics, and runtime estimation."""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from src.config import get_app_data_dir
from src.core.status import format_remaining_time
from src.models import BatteryStatus, DeviceInfo

DEFAULT_RETENTION_DAYS = 14
MAX_SAMPLES_PER_DEVICE = 1500
MIN_SAMPLE_INTERVAL_SEC = 300.0  # 5 min unless battery/status/online changed
MIN_ESTIMATE_SPAN_SEC = 1800.0   # Require >= 30 min discharge window before estimating
MIN_ESTIMATE_DROP_PCT = 1.0      # Require >= 1% net discharge


def get_history_path() -> Path:
    return get_app_data_dir() / "battery_history.json"


@dataclass(frozen=True, slots=True)
class BatterySample:
    """Single compact battery telemetry sample."""

    ts: float                      # Unix epoch seconds
    battery_percent: Optional[int]
    status: str
    is_online: bool
    voltage_mv: Optional[int] = None

    def to_dict(self) -> dict:
        item = {
            "t": round(self.ts, 1),
            "p": self.battery_percent,
            "s": self.status,
            "o": 1 if self.is_online else 0,
        }
        if self.voltage_mv is not None:
            item["v"] = self.voltage_mv
        return item

    @classmethod
    def from_dict(cls, raw: dict) -> Optional["BatterySample"]:
        try:
            ts = float(raw["t"])
            pct = raw.get("p")
            if pct is not None:
                pct = max(0, min(100, int(pct)))
            status = str(raw.get("s", BatteryStatus.UNKNOWN.value))
            online = bool(raw.get("o", 1))
            volt = raw.get("v")
            volt_int = int(volt) if volt is not None else None
            return cls(ts=ts, battery_percent=pct, status=status, is_online=online, voltage_mv=volt_int)
        except Exception:
            return None


@dataclass(slots=True)
class BatterySummary:
    """Aggregated analytics for a device over a requested time window."""

    device_id: str
    window_hours: int
    samples: list[BatterySample] = field(default_factory=list)
    avg_drain_per_hour: Optional[float] = None
    estimated_hours_left: Optional[float] = None
    estimated_text: str = "数据积累中"
    last_charged_at: Optional[datetime] = None
    total_drain_pct: float = 0.0
    daily_drain: dict[str, float] = field(default_factory=dict)
    has_enough_data: bool = False


class BatteryHistoryStore:
    """Thread-safe local JSON store tracking peripheral battery history and drain rates."""

    def __init__(
        self,
        path: Optional[Path] = None,
        *,
        retention_days: int = DEFAULT_RETENTION_DAYS,
        max_samples_per_device: int = MAX_SAMPLES_PER_DEVICE,
        min_sample_interval_sec: float = MIN_SAMPLE_INTERVAL_SEC,
        autosave: bool = True,
    ) -> None:
        self._path = path or get_history_path()
        self._retention_days = max(1, int(retention_days))
        self._max_samples = max(50, int(max_samples_per_device))
        self._min_interval = max(0.0, float(min_sample_interval_sec))
        self._autosave = autosave
        self._lock = threading.RLock()
        self._data: dict[str, list[BatterySample]] = {}
        self._dirty = False
        self._last_save_ts = 0.0
        self.load()

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> None:
        with self._lock:
            self._data.clear()
            if not self._path.exists():
                return
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if not isinstance(raw, dict):
                    return
                devices_map = raw.get("devices", {})
                if not isinstance(devices_map, dict):
                    return
                for dev_id, items in devices_map.items():
                    if not isinstance(dev_id, str) or not isinstance(items, list):
                        continue
                    samples: list[BatterySample] = []
                    for entry in items:
                        if isinstance(entry, dict):
                            parsed = BatterySample.from_dict(entry)
                            if parsed is not None:
                                samples.append(parsed)
                    if samples:
                        samples.sort(key=lambda s: s.ts)
                        self._data[dev_id] = samples
                self._prune_locked(time.time())
            except Exception:
                self._data.clear()

    def save(self, force: bool = False) -> None:
        with self._lock:
            if not self._dirty and not force:
                return
            now = time.time()
            if not force and (now - self._last_save_ts) < 15.0:
                return
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                payload = {
                    "version": 1,
                    "devices": {
                        dev_id: [s.to_dict() for s in samples]
                        for dev_id, samples in self._data.items()
                        if samples
                    },
                }
                tmp_path = self._path.with_suffix(".json.tmp")
                tmp_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                tmp_path.replace(self._path)
                self._dirty = False
                self._last_save_ts = now
            except Exception:
                pass

    def _prune_locked(self, now_ts: float) -> None:
        cutoff = now_ts - self._retention_days * 86400.0
        empty_ids: list[str] = []
        for dev_id, samples in self._data.items():
            kept = [s for s in samples if s.ts >= cutoff]
            if len(kept) > self._max_samples:
                kept = kept[-self._max_samples :]
            if kept:
                if len(kept) != len(samples):
                    self._dirty = True
                self._data[dev_id] = kept
            else:
                empty_ids.append(dev_id)
        for dev_id in empty_ids:
            self._data.pop(dev_id, None)
            self._dirty = True

    def record_devices(self, devices: list[DeviceInfo], now_ts: Optional[float] = None) -> int:
        """Record battery snapshots for devices, throttling steady unchanged readings."""
        ts = now_ts if now_ts is not None else time.time()
        added = 0
        with self._lock:
            for dev in devices:
                if dev.battery_percent is None and dev.status == BatteryStatus.WIRED_POWER:
                    continue
                samples = self._data.setdefault(dev.device_id, [])
                sample = BatterySample(
                    ts=ts,
                    battery_percent=dev.battery_percent,
                    status=dev.status.value,
                    is_online=bool(dev.is_online),
                    voltage_mv=dev.voltage_mv,
                )
                if samples:
                    last = samples[-1]
                    unchanged = (
                        last.battery_percent == sample.battery_percent
                        and last.status == sample.status
                        and last.is_online == sample.is_online
                    )
                    if unchanged and (ts - last.ts) < self._min_interval:
                        continue
                samples.append(sample)
                added += 1
                self._dirty = True
            if added:
                self._prune_locked(ts)
        if added and self._autosave:
            self.save(force=False)
        return added

    def get_samples(
        self,
        device_id: str,
        *,
        window_hours: int = 24,
        now_ts: Optional[float] = None,
    ) -> list[BatterySample]:
        ts = now_ts if now_ts is not None else time.time()
        cutoff = ts - max(1, int(window_hours)) * 3600.0
        with self._lock:
            samples = self._data.get(device_id, [])
            return [s for s in samples if s.ts >= cutoff]

    def clear_device(self, device_id: str) -> None:
        with self._lock:
            if self._data.pop(device_id, None) is not None:
                self._dirty = True
        if self._autosave:
            self.save(force=True)

    def summarize(
        self,
        device_id: str,
        *,
        window_hours: int = 24,
        current_percent: Optional[int] = None,
        current_status: BatteryStatus = BatteryStatus.UNKNOWN,
        now_ts: Optional[float] = None,
    ) -> BatterySummary:
        """Compute drain rate, daily breakdown, last charge time, and ETA."""
        ts = now_ts if now_ts is not None else time.time()
        with self._lock:
            all_samples = list(self._data.get(device_id, []))

        cutoff = ts - max(1, int(window_hours)) * 3600.0
        window_samples = [s for s in all_samples if s.ts >= cutoff]

        summary = BatterySummary(
            device_id=device_id,
            window_hours=window_hours,
            samples=window_samples,
        )

        # Find most recent charging/full timestamp across retained history
        for s in reversed(all_samples):
            if s.status in (BatteryStatus.CHARGING.value, BatteryStatus.FULL.value):
                summary.last_charged_at = datetime.fromtimestamp(s.ts)
                break

        # Compute discharge segments in the requested window
        daily_drain: dict[str, float] = {}
        discharge_pct_sum = 0.0
        discharge_sec_sum = 0.0

        valid_pts = [s for s in window_samples if s.battery_percent is not None]
        for prev, curr in zip(valid_pts, valid_pts[1:]):
            dt = curr.ts - prev.ts
            if dt <= 0 or dt > 6 * 3600.0:
                # Ignore huge gaps (PC off / unmonitored)
                continue
            if prev.status == BatteryStatus.CHARGING.value or curr.status == BatteryStatus.CHARGING.value:
                continue
            if not prev.is_online or not curr.is_online:
                continue
            assert prev.battery_percent is not None and curr.battery_percent is not None
            drop = prev.battery_percent - curr.battery_percent
            if drop >= 0:
                discharge_sec_sum += dt
                if drop > 0:
                    discharge_pct_sum += drop
                    day_key = datetime.fromtimestamp(curr.ts).strftime("%m-%d")
                    daily_drain[day_key] = round(daily_drain.get(day_key, 0.0) + drop, 1)

        summary.total_drain_pct = round(discharge_pct_sum, 1)
        summary.daily_drain = daily_drain

        # Fallback: also look at all retained history if window doesn't have enough data
        rate_pct = discharge_pct_sum
        rate_sec = discharge_sec_sum
        if rate_sec < MIN_ESTIMATE_SPAN_SEC or rate_pct < MIN_ESTIMATE_DROP_PCT:
            all_valid = [s for s in all_samples if s.battery_percent is not None]
            fb_pct = 0.0
            fb_sec = 0.0
            for prev, curr in zip(all_valid, all_valid[1:]):
                dt = curr.ts - prev.ts
                if dt <= 0 or dt > 6 * 3600.0:
                    continue
                if prev.status == BatteryStatus.CHARGING.value or curr.status == BatteryStatus.CHARGING.value:
                    continue
                if not prev.is_online or not curr.is_online:
                    continue
                assert prev.battery_percent is not None and curr.battery_percent is not None
                drop = prev.battery_percent - curr.battery_percent
                if drop >= 0:
                    fb_sec += dt
                    if drop > 0:
                        fb_pct += drop
            if fb_sec >= MIN_ESTIMATE_SPAN_SEC and fb_pct >= MIN_ESTIMATE_DROP_PCT:
                rate_pct = fb_pct
                rate_sec = fb_sec

        if rate_sec >= MIN_ESTIMATE_SPAN_SEC and rate_pct >= MIN_ESTIMATE_DROP_PCT:
            drain_per_hour = rate_pct / (rate_sec / 3600.0)
            summary.avg_drain_per_hour = round(drain_per_hour, 2)
            summary.has_enough_data = True

            eff_pct = current_percent
            if eff_pct is None and valid_pts:
                eff_pct = valid_pts[-1].battery_percent

            if current_status == BatteryStatus.CHARGING:
                summary.estimated_text = "充电中"
            elif current_status == BatteryStatus.WIRED_POWER:
                summary.estimated_text = "有线供电"
            elif eff_pct is not None and drain_per_hour > 0.05:
                hours_left = eff_pct / drain_per_hour
                summary.estimated_hours_left = round(hours_left, 1)
                summary.estimated_text = format_remaining_time(hours_left)
            else:
                summary.estimated_text = "数据积累中"
        else:
            if current_status == BatteryStatus.CHARGING:
                summary.estimated_text = "充电中"
            elif current_status == BatteryStatus.WIRED_POWER:
                summary.estimated_text = "有线供电"
            else:
                summary.estimated_text = "数据积累中"

        return summary
