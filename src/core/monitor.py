"""Device monitoring state manager, cross-backend deduplication, sleep-hold, and worker."""

from __future__ import annotations

import threading
import time
from dataclasses import replace
from datetime import datetime
from typing import Optional

from PyQt6.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from src.backends.bt_ble_gatt import BleGattBackend
from src.backends.bt_pnp import BluetoothPnpBackend
from src.backends.usb_hid_backend import UsbHidBackend
from src.config import AppConfig
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo

SLEEP_HOLD_SECONDS = 180.0
NOTIFY_COOLDOWN_SECONDS = 1800.0

_CATEGORY_ORDER = {
    DeviceCategory.MOUSE: 0,
    DeviceCategory.HEADSET: 1,
    DeviceCategory.KEYBOARD: 2,
    DeviceCategory.OTHER: 3,
}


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
        if chosen.battery_percent is None and fallback.battery_percent is not None:
            chosen.battery_percent = fallback.battery_percent
            chosen.status = fallback.status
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
    """Pure state manager handling sleep-hold retention and low-battery notification cooldown."""

    def __init__(
        self,
        sleep_hold_seconds: float = SLEEP_HOLD_SECONDS,
        notify_cooldown_seconds: float = NOTIFY_COOLDOWN_SECONDS,
    ) -> None:
        self.sleep_hold_seconds = sleep_hold_seconds
        self.notify_cooldown_seconds = notify_cooldown_seconds
        self._cache: dict[str, tuple[DeviceInfo, float]] = {}
        self._last_notified: dict[str, tuple[float, int]] = {}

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
            self._cache[dev.device_id] = (dev, now_ts)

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
    ) -> list[DeviceInfo]:
        if not enabled:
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


class DeviceMonitorWorker(QObject):
    """Background polling worker executing Bluetooth & USB HID scans in a QThread."""

    devices_updated = pyqtSignal(list, object)  # (list[DeviceInfo], datetime)
    low_battery_alerts = pyqtSignal(list)  # list[DeviceInfo]
    diagnostics_ready = pyqtSignal(dict)
    scan_started = pyqtSignal()
    scan_error = pyqtSignal(str)

    def __init__(self, config: AppConfig, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._bt_pnp = BluetoothPnpBackend()
        self._ble_gatt = BleGattBackend()
        self._usb_hid = UsbHidBackend()
        self._state = DeviceStateManager()
        self._lock = threading.Lock()
        self._timer: Optional[QTimer] = None
        self._last_devices: list[DeviceInfo] = []

    @pyqtSlot()
    def start(self) -> None:
        if self._timer is None:
            self._timer = QTimer(self)
            self._timer.timeout.connect(self.refresh_now)
        self._timer.start(max(5, self._config.poll_interval_sec) * 1000)
        self.refresh_now()

    @pyqtSlot()
    def stop(self) -> None:
        if self._timer is not None:
            self._timer.stop()

    @pyqtSlot(object)
    def update_config(self, config: AppConfig) -> None:
        self._config = config
        if self._timer is not None and self._timer.isActive():
            self._timer.setInterval(max(5, self._config.poll_interval_sec) * 1000)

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
            return reconciled

    @pyqtSlot()
    def refresh_now(self) -> None:
        self.scan_started.emit()
        try:
            devices = self.scan_once_sync()
            now = datetime.now()
            self.devices_updated.emit(devices, now)

            alerts = self._state.check_low_battery_alerts(
                devices,
                enabled=self._config.enable_low_battery_notify,
                threshold=self._config.low_battery_threshold,
                per_device_thresholds=self._config.device_low_thresholds,
            )
            if alerts:
                self.low_battery_alerts.emit(alerts)
        except Exception as exc:
            self.scan_error.emit(str(exc))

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
