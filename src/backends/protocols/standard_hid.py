"""Universal standard USB/BT HID battery usage page protocol handler."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.backends.base import HidProtocolHandler, PhysicalHidGroup
from src.backends.hid_transport import read_standard_usage_value
from src.brands import classify_device, detect_brand
from src.models import (
    BatteryStatus,
    ConnectionType,
    DeviceInfo,
    HidDeviceNode,
    HidValueCapInfo,
)

# HID Battery Strength (UsagePage 0x0006, Usage 0x0020)
# HID Power Device / Battery System RemainingCapacity (UsagePage 0x0084/0x0085, Usage 0x0066)
BATTERY_USAGE_TARGETS: set[tuple[int, int]] = {
    (0x0006, 0x0020),
    (0x0084, 0x0066),
    (0x0085, 0x0066),
}

CHARGING_USAGE_TARGETS: set[tuple[int, int]] = {
    (0x0084, 0x0044),
    (0x0085, 0x0044),
    (0x0084, 0x00D0),
    (0x0085, 0x00D0),
}


def normalize_hid_battery_value(raw: int, logical_min: int, logical_max: int) -> Optional[int]:
    """Scale a raw HID logical battery value into 0..100 percent."""
    if logical_max > logical_min:
        if raw < logical_min or raw > logical_max:
            return None
        return max(0, min(100, round(((raw - logical_min) * 100.0) / (logical_max - logical_min))))
    if 0 <= raw <= 100:
        return int(raw)
    return None


def find_battery_caps(group: PhysicalHidGroup) -> list[tuple[HidDeviceNode, HidValueCapInfo]]:
    matches: list[tuple[HidDeviceNode, HidValueCapInfo]] = []
    for node in group.nodes:
        for cap in node.value_caps:
            if cap.report_type not in (0, 2):
                continue
            for u in range(cap.usage_min, cap.usage_max + 1):
                if (cap.usage_page, u) in BATTERY_USAGE_TARGETS:
                    matches.append((node, cap))
                    break
    return matches


def find_charging_caps(group: PhysicalHidGroup) -> list[tuple[HidDeviceNode, HidValueCapInfo]]:
    matches: list[tuple[HidDeviceNode, HidValueCapInfo]] = []
    for node in group.nodes:
        for cap in node.value_caps:
            if cap.report_type not in (0, 2):
                continue
            for u in range(cap.usage_min, cap.usage_max + 1):
                if (cap.usage_page, u) in CHARGING_USAGE_TARGETS:
                    matches.append((node, cap))
                    break
    return matches


class StandardHidBatteryProtocol(HidProtocolHandler):
    """Queries any brand peripheral implementing standard HID battery usages."""

    name = "Standard HID Battery"
    priority = 80  # Fallback after vendor-specific handlers

    def can_handle(self, group: PhysicalHidGroup) -> bool:
        # Avoid reporting host laptop ACPI/UPS internal batteries (often VID 0x0000 or UPS UP 0x0084)
        if group.vid == 0x0000:
            return False
        return bool(find_battery_caps(group))

    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        caps = find_battery_caps(group)
        if not caps:
            return []

        pct: Optional[int] = None
        for node, cap in caps:
            raw = read_standard_usage_value(node, cap)
            if raw is None:
                continue
            norm = normalize_hid_battery_value(raw, cap.logical_min, cap.logical_max)
            if norm is not None:
                pct = norm
                break

        if pct is None:
            return []

        is_charging = False
        for node, cap in find_charging_caps(group):
            cval = read_standard_usage_value(node, cap)
            if cval is not None and cval > 0:
                is_charging = True
                break

        name = group.best_name()
        brand = detect_brand(vid=group.vid, manufacturer=group.manufacturer, product_name=name)
        cat = classify_device(name=name, hid_usages=group.all_usages())
        conn_type = (
            ConnectionType.BLUETOOTH
            if group.is_bluetooth
            else (
                ConnectionType.WIRELESS_24G
                if any(k in name.lower() for k in ("receiver", "dongle", "2.4g", "wireless"))
                else ConnectionType.WIRED
            )
        )

        if is_charging:
            status = BatteryStatus.FULL if pct == 100 else BatteryStatus.CHARGING
        else:
            status = BatteryStatus.DISCHARGING

        return [
            DeviceInfo(
                device_id=f"usb:{group.container_key}",
                name=name,
                brand=brand,
                category=cat,
                connection=conn_type,
                battery_percent=pct,
                status=status,
                protocol="标准 HID Battery",
                vid=group.vid,
                pid=group.pid,
                is_online=True,
                last_updated=datetime.now(),
            )
        ]
