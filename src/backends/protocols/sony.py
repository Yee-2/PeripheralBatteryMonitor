"""Sony PULSE 3D / INZONE / DualSense HID battery protocol handler."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.backends.base import HidProtocolHandler, PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo

SONY_VID = 0x054C
PULSE_3D_PID = 0x0D5E
DUALSENSE_PIDS = {0x0CE6, 0x0DF2}
DUALSHOCK_4_PIDS = {0x05C4, 0x09CC}


def parse_pulse_3d_report(report: bytes) -> Optional[tuple[int, BatteryStatus]]:
    """Parse Sony PULSE 3D report 0xB0 -> (percent, status)."""
    if len(report) < 8 or report[0] != 0xB0:
        return None
    connected = (report[4] & 0x08) != 0
    if not connected:
        return None
    raw_level = report[3]
    if raw_level == 0x80:
        return 100, BatteryStatus.CHARGING
    pct = max(0, min(100, int(raw_level)))
    return pct, BatteryStatus.DISCHARGING


def parse_dualsense_usb_report(report: bytes) -> Optional[tuple[int, BatteryStatus]]:
    """Parse Sony DualSense USB input report 0x01 byte 53."""
    if len(report) < 55 or report[0] != 0x01:
        return None
    bat_byte = report[53]
    lvl = bat_byte & 0x0F
    chg_state = (bat_byte >> 4) & 0x0F
    pct = min(100, lvl * 10 + 5) if lvl <= 9 else 100
    if chg_state == 0x02:
        status = BatteryStatus.FULL
        pct = 100
    elif chg_state == 0x01:
        status = BatteryStatus.CHARGING
    else:
        status = BatteryStatus.DISCHARGING
    return pct, status


class SonyHidProtocol(HidProtocolHandler):
    """Queries Sony PULSE 3D headsets and DualSense/DualShock controllers."""

    name = "Sony HID"
    priority = 28

    def can_handle(self, group: PhysicalHidGroup) -> bool:
        if group.vid != SONY_VID:
            return False
        return group.pid in ({PULSE_3D_PID} | DUALSENSE_PIDS | DUALSHOCK_4_PIDS)

    def _query_pulse_3d(self, group: PhysicalHidGroup) -> Optional[DeviceInfo]:
        nodes = group.find_nodes(usage_page=0xFF01, usage=0x0020) or group.find_nodes(interface_num=3)
        for node in nodes:
            try:
                with HidConnection(node) as conn:
                    latest: Optional[tuple[int, BatteryStatus]] = None
                    for _ in range(16):
                        pkt = conn.read(timeout_ms=30)
                        if not pkt:
                            break
                        parsed = parse_pulse_3d_report(pkt)
                        if parsed:
                            latest = parsed
                    if not latest:
                        pkt = conn.get_input_report(0xB0, length=node.in_len or 8)
                        latest = parse_pulse_3d_report(pkt) if pkt else None
                    if not latest:
                        continue
                    pct, status = latest
                    return DeviceInfo(
                        device_id=f"usb:{group.container_key}",
                        name=group.best_name("Sony PULSE 3D"),
                        brand="Sony",
                        category=DeviceCategory.HEADSET,
                        connection=ConnectionType.WIRELESS_24G,
                        battery_percent=pct,
                        status=status,
                        protocol="Sony PULSE 3D HID",
                        vid=group.vid,
                        pid=group.pid,
                        is_online=True,
                        last_updated=datetime.now(),
                    )
            except Exception:
                continue
        return None

    def _query_dualsense(self, group: PhysicalHidGroup) -> Optional[DeviceInfo]:
        nodes = group.find_nodes(usage_page=0x0001, usage=0x0005)
        for node in nodes:
            try:
                with HidConnection(node) as conn:
                    pkt = conn.read(timeout_ms=250)
                    parsed = parse_dualsense_usb_report(pkt) if pkt else None
                    if not parsed:
                        continue
                    pct, status = parsed
                    return DeviceInfo(
                        device_id=f"usb:{group.container_key}",
                        name=group.best_name("Sony DualSense"),
                        brand="Sony",
                        category=DeviceCategory.OTHER,
                        connection=ConnectionType.BLUETOOTH if group.is_bluetooth else ConnectionType.WIRED,
                        battery_percent=pct,
                        status=status,
                        protocol="Sony DualSense HID",
                        vid=group.vid,
                        pid=group.pid,
                        is_online=True,
                        last_updated=datetime.now(),
                    )
            except Exception:
                continue
        return None

    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        if group.pid == PULSE_3D_PID:
            dev = self._query_pulse_3d(group)
            return [dev] if dev else []
        if group.pid in DUALSENSE_PIDS and not group.is_bluetooth:
            dev = self._query_dualsense(group)
            return [dev] if dev else []
        return []
