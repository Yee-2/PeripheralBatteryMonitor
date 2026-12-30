"""Device monitoring state manager, cross-backend deduplication, sleep-hold, and worker."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Optional

from PyQt6.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from src.backends.bt_ble_gatt import BleGattBackend
from src.backends.bt_pnp import BluetoothPnpBackend
from src.backends.usb_hid_backend import UsbHidBackend
from src.config import AppConfig
from src.core.history import BatteryHistoryStore
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo

SLEEP_HOLD_SECONDS = 180.0
NOTIFY_COOLDOWN_SECONDS = 1800.0
EVENT_NOTIFY_COOLDOWN_SECONDS = 120.0

_CATEGORY_ORDER = {
    DeviceCategory.MOUSE: 0,
    DeviceCategory.HEADSET: 1,
    DeviceCategory.KEYBOARD: 2,
    DeviceCategory.OTHER: 3,
}


@dataclass(frozen=True, slots=True)
class SmartAlert:
    """Structured smart notification event (full charge / disconnect / reconnect)."""

    kind: str  # "full_charge" | "disconnect" | "reconnect"
    device: DeviceInfo
    title: str
    message: str


def is_in_quiet_hours(
    now_dt: Optional[datetime],
    *,
    enabled: bool,
    start_hhmm: str = "23:00",
    end_hhmm: str = "08:00",
) -> bool:
    """Return True if local time falls inside the configured Do-Not-Disturb window."""
    if not enabled:
        return False
    dt = now_dt or datetime.now()
    try:
        sh, sm = (int(x) for x in start_hhmm.split(":"))
        eh, em = (int(x) for x in end_hhmm.split(":"))
    except Exception:
        return False
    cur = dt.hour * 60 + dt.minute
    start = sh * 60 + sm
    end = eh * 60 + em
    if start == end:
        return True
    if start < end:
        return start <= cur < end
    # Overnight window (e.g. 23:00 -> 08:00)
    return cur >= start or cur < end


def merge_backend_devices(
    bt_pnp_devs: list[DeviceInfo],
    ble_devs: list[DeviceInfo],
    usb_devs: list[DeviceInfo],
) -> list[DeviceInfo]:
    """Merge and deduplicate devices discovered across BT PnP, BLE GATT, and USB HID."""
    by_mac: dict[str, DeviceInfo] = {}
    others: list[DeviceInfo] = []

    def _merge_bt(dev: DeviceInfo, priority_new: int) -> None:
        mac = dev.normalized_mac()
        if not mac:
            others.append(dev)
            return
        existing = by_mac.get(mac)
        if existing is None:
            dev.extra.setdefault("_bt_prio", priority_new)
            by_mac[mac] = dev
            return

        existing_prio = int(existing.extra.get("_bt_prio", 0))
        if priority_new > existing_prio:
            chosen, fallback = dev, existing
            chosen.extra["_bt_prio"] = priority_new
        else:
            chosen, fallback = existing, dev

        if chosen.category == DeviceCategory.OTHER and fallback.category != DeviceCategory.OTHER:
            chosen.category = fallback.category
        if chosen.vid is None and fallback.vid is not None:
            chosen.vid = fallback.vid
        if chosen.pid is None and fallback.pid is not None:
            chosen.pid = fallback.pid
        if chosen.brand == "未知品牌" and fallback.brand != "未知品牌":
            chosen.brand = fallback.brand
        if chosen.voltage_mv is None and fallback.voltage_mv is not None:
            chosen.voltage_mv = fallback.voltage_mv
        if chosen.battery_percent is None and fallback.battery_percent is not None:
            chosen.battery_percent = fallback.battery_percent
            chosen.status = fallback.status
        elif chosen.status == BatteryStatus.UNKNOWN and fallback.status != BatteryStatus.UNKNOWN:
            chosen.status = fallback.status
        # Merge non-internal extra metadata without overwriting richer chosen values
        for k, v in fallback.extra.items():
            if not k.startswith("_") and v is not None and k not in chosen.extra:
                chosen.extra[k] = v
        by_mac[mac] = chosen

    # Priority: USB/BT HID++ (3) > BLE GATT (2) > BT PnP (1)
    for d in bt_pnp_devs:
        _merge_bt(d, 1)
    for d in ble_devs:
        _merge_bt(d, 2)
    for d in usb_devs:
        if d.connection == ConnectionType.BLUETOOTH and d.normalized_mac():
            _merge_bt(d, 3)
        else:
            others.append(d)

    merged: list[DeviceInfo] = []
    for d in list(by_mac.values()) + others:
        d.extra.pop("_bt_prio", None)
        merged.append(d)

    merged.sort(
        key=lambda d: (
            0 if d.battery_percent is not None else 1,
            _CATEGORY_ORDER.get(d.category, 9),
            d.name.lower(),
        )
    )
    return merged


class DeviceStateManager:
    """Pure state manager handling sleep-hold retention, low-battery & smart lifecycle alerts."""

    def __init__(
        self,
        sleep_hold_seconds: float = SLEEP_HOLD_SECONDS,
        notify_cooldown_seconds: float = NOTIFY_COOLDOWN_SECONDS,
        event_cooldown_seconds: float = EVENT_NOTIFY_COOLDOWN_SECONDS,
    ) -> None:
        self.sleep_hold_seconds = sleep_hold_seconds
        self.notify_cooldown_seconds = notify_cooldown_seconds
        self.event_cooldown_seconds = event_cooldown_seconds
        self._cache: dict[str, tuple[DeviceInfo, float]] = {}
        self._last_notified: dict[str, tuple[float, int]] = {}
        self._last_full_notified: dict[str, float] = {}
        self._last_event_notified: dict[tuple[str, str], float] = {}
        self._prev_snapshot: dict[str, DeviceInfo] = {}
        self._has_baseline: bool = False

    def reconcile(
        self,
        fresh_devices: list[DeviceInfo],
        *,
        present_containers: Optional[set[str]] = None,
        now_monotonic: Optional[float] = None,
    ) -> list[DeviceInfo]:
        now_ts = now_monotonic if now_monotonic is not None else time.monotonic()
        fresh_ids = {d.device_id for d in fresh_devices}
        result: list[DeviceInfo] = list(fresh_devices)

        for dev in fresh_devices:
            prev_entry = self._cache.get(dev.device_id)
            if prev_entry is not None:
                prev_dev = prev_entry[0]
                generic_names = {"usb receiver", "logitech wireless device", "ble 外设", "wireless device"}
                if dev.name.strip().lower() in generic_names and prev_dev.name.strip().lower() not in generic_names:
                    dev = replace(dev, name=prev_dev.name)
            self._cache[dev.device_id] = (dev, now_ts)
        # Keep result aligned with any preserved real names
        result = [self._cache[d.device_id][0] for d in fresh_devices]

        expired_ids: list[str] = []
        for dev_id, (prev_dev, last_seen) in self._cache.items():
            if dev_id in fresh_ids:
                continue

            # Wired or non-battery devices disappear immediately if not enumerated
            if prev_dev.battery_percent is None or prev_dev.connection != ConnectionType.WIRELESS_24G:
                expired_ids.append(dev_id)
                continue

            # Check if the 2.4G receiver container is still physically connected
            container_key = prev_dev.extra.get("container_key")
            if present_containers is not None and container_key:
                if container_key not in present_containers:
                    expired_ids.append(dev_id)
                    continue

            age = now_ts - last_seen
            if age <= self.sleep_hold_seconds:
                sleeping_dev = replace(
                    prev_dev,
                    status=BatteryStatus.SLEEPING,
                    is_online=False,
                    extra={**prev_dev.extra, "sleeping_cached": True},
                )
                result.append(sleeping_dev)
            else:
                expired_ids.append(dev_id)

        for dev_id in expired_ids:
            self._cache.pop(dev_id, None)

        # Keep notification maps bounded for long-running stability
        active_or_cached = set(self._cache.keys()) | fresh_ids
        stale_cutoff = now_ts - max(self.notify_cooldown_seconds * 4, 7200.0)
        for dev_id in list(self._last_notified.keys()):
            if dev_id not in active_or_cached and self._last_notified[dev_id][0] < stale_cutoff:
                self._last_notified.pop(dev_id, None)
        for dev_id in list(self._last_full_notified.keys()):
            if dev_id not in active_or_cached and self._last_full_notified[dev_id] < stale_cutoff:
                self._last_full_notified.pop(dev_id, None)
        for key in list(self._last_event_notified.keys()):
            if self._last_event_notified[key] < stale_cutoff:
                self._last_event_notified.pop(key, None)

        result.sort(
            key=lambda d: (
                0 if d.battery_percent is not None else 1,
                _CATEGORY_ORDER.get(d.category, 9),
                d.name.lower(),
            )
        )
        return result

    def check_low_battery_alerts(
        self,
        devices: list[DeviceInfo],
        *,
        enabled: bool,
        threshold: int,
        per_device_thresholds: Optional[dict[str, int]] = None,
        now_monotonic: Optional[float] = None,
        quiet_hours: bool = False,
    ) -> list[DeviceInfo]:
        if not enabled or quiet_hours:
            return []
        now_ts = now_monotonic if now_monotonic is not None else time.monotonic()
        alerts: list[DeviceInfo] = []

        for dev in devices:
            if dev.battery_percent is None or not dev.is_online:
                continue
            if dev.status not in (BatteryStatus.DISCHARGING, BatteryStatus.UNKNOWN):
                continue
            eff_threshold = threshold
            if per_device_thresholds:
                override = per_device_thresholds.get(dev.device_id)
                if isinstance(override, int) and override > 0:
                    eff_threshold = override
            if dev.battery_percent > eff_threshold:
                continue

            prev = self._last_notified.get(dev.device_id)
            if prev is not None:
                prev_ts, prev_pct = prev
                elapsed = now_ts - prev_ts
                dropped_enough = dev.battery_percent <= (prev_pct - 10)
                if elapsed < self.notify_cooldown_seconds and not dropped_enough:
                    continue

            self._last_notified[dev.device_id] = (now_ts, dev.battery_percent)
            alerts.append(dev)

        return alerts

    def check_smart_alerts(
        self,
        devices: list[DeviceInfo],
        *,
        notify_full_charge: bool = False,
        notify_disconnect: bool = False,
        notify_reconnect: bool = False,
        quiet_hours: bool = False,
        now_monotonic: Optional[float] = None,
    ) -> list[SmartAlert]:
        """Detect full-charge, disconnect, and reconnect transitions with cooldown dedup."""
        now_ts = now_monotonic if now_monotonic is not None else time.monotonic()
        cur_map = {d.device_id: d for d in devices}
        alerts: list[SmartAlert] = []

        if self._has_baseline and not quiet_hours:
            # 1. Disconnect transitions (was online, now missing or offline)
            if notify_disconnect:
                for dev_id, prev_dev in self._prev_snapshot.items():
                    if not prev_dev.is_online:
                        continue
                    curr = cur_map.get(dev_id)
                    if curr is None or not curr.is_online:
                        ev_key = (dev_id, "disconnect")
                        last_ts = self._last_event_notified.get(ev_key, -1e9)
                        if (now_ts - last_ts) >= self.event_cooldown_seconds:
                            self._last_event_notified[ev_key] = now_ts
                            alerts.append(
                                SmartAlert(
                                    kind="disconnect",
                                    device=prev_dev,
                                    title="外设断开连接",
                                    message=f"{prev_dev.name} ({prev_dev.category.label}) 已断开或进入休眠。",
                                )
                            )

            # 2. Reconnect transitions (was offline/sleeping or absent, now online)
            if notify_reconnect:
                for dev_id, curr in cur_map.items():
                    if not curr.is_online:
                        continue
                    prev_dev = self._prev_snapshot.get(dev_id)
                    if prev_dev is None or not prev_dev.is_online:
                        ev_key = (dev_id, "reconnect")
                        last_ts = self._last_event_notified.get(ev_key, -1e9)
                        if (now_ts - last_ts) >= self.event_cooldown_seconds:
                            self._last_event_notified[ev_key] = now_ts
                            pct_str = (
                                f"（当前电量 {curr.battery_percent}%）"
                                if curr.battery_percent is not None
                                else ""
                            )
                            alerts.append(
                                SmartAlert(
                                    kind="reconnect",
                                    device=curr,
                                    title="外设已重新连接",
                                    message=f"{curr.name} ({curr.category.label}) 已恢复在线{pct_str}。",
                                )
                            )

            # 3. Full-charge transitions (was charging / <100%, now FULL or 100% while plugged)
            if notify_full_charge:
                for dev_id, curr in cur_map.items():
                    if not curr.is_online or curr.battery_percent is None:
                        continue
                    prev_dev = self._prev_snapshot.get(dev_id)
                    is_now_full = curr.status == BatteryStatus.FULL or (
                        curr.status == BatteryStatus.CHARGING and curr.battery_percent >= 100
                    )
                    was_charging_below = prev_dev is not None and (
                        prev_dev.status == BatteryStatus.CHARGING
                        and (prev_dev.battery_percent is None or prev_dev.battery_percent < 100)
                    )
                    was_not_full = prev_dev is not None and prev_dev.status != BatteryStatus.FULL
                    if is_now_full and (was_charging_below or (curr.status == BatteryStatus.FULL and was_not_full)):
                        last_full = self._last_full_notified.get(dev_id, -1e9)
                        if (now_ts - last_full) >= self.notify_cooldown_seconds:
                            self._last_full_notified[dev_id] = now_ts
                            alerts.append(
                                SmartAlert(
                                    kind="full_charge",
                                    device=curr,
                                    title="外设已充满电",
                                    message=f"{curr.name} ({curr.category.label}) 电量已达 100%，可拔除充电线。",
                                )
                            )

        self._prev_snapshot = {d.device_id: d for d in devices}
        self._has_baseline = True
        return alerts


class DeviceMonitorWorker(QObject):
    """Background polling worker executing coalesced Bluetooth & USB HID scans in a QThread."""

    devices_updated = pyqtSignal(list, object)  # (list[DeviceInfo], datetime)
    low_battery_alerts = pyqtSignal(list)  # list[DeviceInfo]
    smart_alerts = pyqtSignal(list)  # list[SmartAlert]
    diagnostics_ready = pyqtSignal(dict)
    scan_started = pyqtSignal()
    scan_error = pyqtSignal(str)

    def __init__(
        self,
        config: AppConfig,
        history_store: Optional[BatteryHistoryStore] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._bt_pnp = BluetoothPnpBackend()
        self._ble_gatt = BleGattBackend()
        self._usb_hid = UsbHidBackend()
        self._state = DeviceStateManager()
        self.history_store = history_store or BatteryHistoryStore()
        self._lock = threading.Lock()
        self._timer: Optional[QTimer] = None
        self._last_devices: list[DeviceInfo] = []
        self._scan_in_progress = False
        self._rescan_requested = False
        self._window_visible = True

    @pyqtSlot(bool)
    def set_window_visible(self, visible: bool) -> None:
        self._window_visible = bool(visible)
        self._update_timer_interval()

    def _effective_interval_ms(self) -> int:
        base_sec = max(5, int(self._config.poll_interval_sec))
        # Gentle adaptive polling when low-power mode is on or UI is hidden with no active charging
        if self._config.low_power_mode and not self._window_visible:
            base_sec = min(300, max(base_sec, int(base_sec * 1.8)))
        elif not self._window_visible and self._last_devices:
            any_charging = any(d.status == BatteryStatus.CHARGING for d in self._last_devices)
            all_sleeping = all(not d.is_online for d in self._last_devices)
            if all_sleeping:
                base_sec = min(300, max(base_sec, int(base_sec * 1.5)))
            elif not any_charging and base_sec < 15:
                base_sec = 15
        return base_sec * 1000

    def _update_timer_interval(self) -> None:
        if self._timer is not None and self._timer.isActive():
            target_ms = self._effective_interval_ms()
            if self._timer.interval() != target_ms:
                self._timer.setInterval(target_ms)

    @pyqtSlot()
    def start(self) -> None:
        if self._timer is None:
            self._timer = QTimer(self)
            self._timer.timeout.connect(self.refresh_now)
        self._timer.start(self._effective_interval_ms())
        self.refresh_now()

    @pyqtSlot()
    def stop(self) -> None:
        if self._timer is not None:
            self._timer.stop()
        try:
            self.history_store.save(force=True)
        except Exception:
            pass

    @pyqtSlot(object)
    def update_config(self, config: AppConfig) -> None:
        self._config = config
        self._update_timer_interval()

    def scan_once_sync(self) -> list[DeviceInfo]:
        """Execute one full cross-backend scan synchronously (also used by --probe)."""
        with self._lock:
            bt_pnp_devs = self._bt_pnp.scan()
            ble_devs = self._ble_gatt.scan()
            usb_devs = self._usb_hid.scan()

            merged = merge_backend_devices(bt_pnp_devs, ble_devs, usb_devs)
            reconciled = self._state.reconcile(
                merged,
                present_containers=self._usb_hid.last_present_containers,
            )
            self._last_devices = reconciled
            try:
                self.history_store.record_devices(reconciled)
            except Exception:
                pass
            return reconciled

    @pyqtSlot()
    def refresh_now(self) -> None:
        if self._scan_in_progress:
            # Coalesce overlapping triggers into a single follow-up scan
            self._rescan_requested = True
            return

        self._scan_in_progress = True
        try:
            while True:
                self._rescan_requested = False
                self.scan_started.emit()
                try:
                    devices = self.scan_once_sync()
                    now = datetime.now()
                    self.devices_updated.emit(devices, now)

                    in_quiet = is_in_quiet_hours(
                        now,
                        enabled=self._config.quiet_hours_enabled,
                        start_hhmm=self._config.quiet_hours_start,
                        end_hhmm=self._config.quiet_hours_end,
                    )
                    alerts = self._state.check_low_battery_alerts(
                        devices,
                        enabled=self._config.enable_low_battery_notify,
                        threshold=self._config.low_battery_threshold,
                        per_device_thresholds=self._config.device_low_thresholds,
                        quiet_hours=in_quiet,
                    )
                    if alerts:
                        self.low_battery_alerts.emit(alerts)

                    ev_alerts = self._state.check_smart_alerts(
                        devices,
                        notify_full_charge=self._config.notify_full_charge,
                        notify_disconnect=self._config.notify_disconnect,
                        notify_reconnect=self._config.notify_reconnect,
                        quiet_hours=in_quiet,
                    )
                    if ev_alerts:
                        self.smart_alerts.emit(ev_alerts)

                    self._update_timer_interval()
                except Exception as exc:
                    self.scan_error.emit(str(exc))

                if not self._rescan_requested:
                    break
        finally:
            self._scan_in_progress = False

    @pyqtSlot()
    def collect_diagnostics(self) -> None:
        with self._lock:
            bt_records = []
            try:
                bt_records = [
                    {
                        "instance_id": r.instance_id,
                        "friendly_name": r.friendly_name,
                        "device_class": r.device_class,
                        "is_connected": r.is_connected,
                        "battery_percent": r.battery_percent,
                        "bt_address": r.bt_address,
                        "bt_cod": f"0x{r.bt_cod:06X}" if r.bt_cod else None,
                    }
                    for r in self._bt_pnp.collect_raw_records()
                ]
            except Exception as exc:
                bt_records = [{"error": str(exc)}]

            payload = {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "recognized_devices": [d.to_dict() for d in self._last_devices],
                "usb_hid_groups": self._usb_hid.last_diagnostics,
                "bluetooth_pnp_records": bt_records,
            }
            self.diagnostics_ready.emit(payload)
