"""SteelSeries Arctis / Nova / Aerox HID battery protocol handler."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.backends.base import HidProtocolHandler, PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.brands import classify_device
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo

STEELSERIES_VID = 0x1038

ARCTIS_7_PIDS = {0x1260, 0x12AD, 0x1252, 0x1280}
ARCTIS_1_PIDS = {0x12B3, 0x12B6, 0x12D5, 0x12D7}
ARCTIS_9_PIDS = {0x12C2, 0x12C4}
ARCTIS_7_PLUS_PIDS = {0x220E, 0x2212, 0x2216, 0x2236}
ARCTIS_NOVA_7_DISCRETE_PIDS = {0x2202, 0x2206, 0x220A, 0x223A, 0x227A, 0x22A4}
ARCTIS_NOVA_7_PCT_PIDS = {0x22A1, 0x227E, 0x2258, 0x229E, 0x22AD, 0x22A9, 0x22A5, 0x22A7, 0x2232, 0x2253}
ARCTIS_NOVA_PRO_PIDS = {0x12E0, 0x12E5}


def _scale_range(val: int, src_min: int, src_max: int) -> int:
    if src_max <= src_min:
        return 0
    clamped = max(src_min, min(src_max, val))
    return round(((clamped - src_min) * 100.0) / (src_max - src_min))


def parse_arctis_7_battery(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    if len(resp) < 3:
        return None
    pct = max(0, min(100, int(resp[2])))
    return pct, BatteryStatus.FULL if pct == 100 else BatteryStatus.DISCHARGING


def parse_arctis_1_battery(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    if len(resp) < 4 or resp[2] == 0x01:
        return None
    pct = max(0, min(100, int(resp[3])))
    return pct, BatteryStatus.FULL if pct == 100 else BatteryStatus.DISCHARGING


def parse_arctis_9_battery(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    if len(resp) < 5:
        return None
    pct = _scale_range(resp[3], 0x64, 0x9A)
    status = BatteryStatus.CHARGING if resp[4] == 0x01 else BatteryStatus.DISCHARGING
    if pct == 100 and status == BatteryStatus.CHARGING:
        status = BatteryStatus.FULL
    return pct, status


def parse_arctis_7_plus_battery(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    if len(resp) < 4 or resp[1] == 0x01:
        return None
    pct = _scale_range(resp[2], 0, 4)
    status = BatteryStatus.CHARGING if resp[3] == 0x01 else BatteryStatus.DISCHARGING
    return pct, status


def parse_arctis_nova_7_battery(
    resp: bytes, discrete: bool = False
) -> Optional[tuple[int, BatteryStatus]]:
    if len(resp) < 4 or resp[3] == 0x00:
        return None
    status = (
        BatteryStatus.CHARGING if resp[3] in (0x01, 0x02) else BatteryStatus.DISCHARGING
    )
    pct = _scale_range(resp[2], 0, 4) if discrete else max(0, min(100, int(resp[2])))
    if pct == 100 and status == BatteryStatus.CHARGING:
        status = BatteryStatus.FULL
    return pct, status


def parse_arctis_nova_pro_battery(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    if len(resp) < 16 or resp[15] == 0x01:
        return None
    status = BatteryStatus.CHARGING if resp[15] == 0x02 else BatteryStatus.DISCHARGING
    pct = _scale_range(resp[6], 0, 8)
    return pct, status


class SteelSeriesHidProtocol(HidProtocolHandler):
    """Queries SteelSeries Arctis / Nova headsets over vendor HID endpoints."""

    name = "SteelSeries HID"
    priority = 20

    def can_handle(self, group: PhysicalHidGroup) -> bool:
        if group.vid != STEELSERIES_VID:
            return False
        known = (
            ARCTIS_7_PIDS
            | ARCTIS_1_PIDS
            | ARCTIS_9_PIDS
            | ARCTIS_7_PLUS_PIDS
            | ARCTIS_NOVA_7_DISCRETE_PIDS
            | ARCTIS_NOVA_7_PCT_PIDS
            | ARCTIS_NOVA_PRO_PIDS
        )
        if group.pid in known:
            return True
        return bool(group.find_nodes(usage_page=0xFFC0) or group.find_nodes(usage_page=0xFF43))

    def _pick_node(self, group: PhysicalHidGroup):
        if group.pid in ARCTIS_7_PIDS or group.pid in ARCTIS_1_PIDS:
            nodes = group.find_nodes(usage_page=0xFF43)
            if nodes:
                return nodes[0]
        if group.pid in ARCTIS_7_PLUS_PIDS | ARCTIS_NOVA_7_DISCRETE_PIDS | ARCTIS_NOVA_7_PCT_PIDS:
            nodes = group.find_nodes(usage_page=0xFFC0)
            if nodes:
                return nodes[0]
        if group.pid in ARCTIS_NOVA_PRO_PIDS:
            nodes = group.find_nodes(interface_num=4) or [
                n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len >= 16
            ]
            if nodes:
                return nodes[0]
        nodes = (
            group.find_nodes(usage_page=0xFFC0)
            or group.find_nodes(usage_page=0xFF43)
            or [n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len > 0]
        )
        return nodes[0] if nodes else None

    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        node = self._pick_node(group)
        if node is None:
            return []

        pid = group.pid
        if pid in ARCTIS_7_PIDS:
            req, parser = bytes([0x06, 0x18]), parse_arctis_7_battery
        elif pid in ARCTIS_1_PIDS:
            req, parser = bytes([0x06, 0x12]), parse_arctis_1_battery
        elif pid in ARCTIS_9_PIDS:
            req, parser = bytes([0x00, 0x20]), parse_arctis_9_battery
        elif pid in ARCTIS_7_PLUS_PIDS:
            req, parser = bytes([0x00, 0xB0]), parse_arctis_7_plus_battery
        elif pid in ARCTIS_NOVA_7_DISCRETE_PIDS:
            req = bytes([0x00, 0xB0])
            parser = lambda r: parse_arctis_nova_7_battery(r, discrete=True)
        elif pid in ARCTIS_NOVA_PRO_PIDS:
            req = bytes([0x06, 0xB0]) + bytes(29)
            parser = parse_arctis_nova_pro_battery
        else:
            req = bytes([0x00, 0xB0])
            parser = lambda r: parse_arctis_nova_7_battery(r, discrete=False)

        try:
            with HidConnection(node) as conn:
                conn.drain(8)
                resp = conn.write_read(req, timeout_ms=700)
                parsed = parser(resp) if resp else None
                if not parsed:
                    return []
                pct, status = parsed
                name = group.best_name("SteelSeries Arctis Headset")
                cat = classify_device(name=name, hid_usages=group.all_usages(), protocol_hint=DeviceCategory.HEADSET)
                conn_type = ConnectionType.BLUETOOTH if group.is_bluetooth else ConnectionType.WIRELESS_24G
                return [
                    DeviceInfo(
                        device_id=f"usb:{group.container_key}",
                        name=name,
                        brand="SteelSeries",
                        category=cat,
                        connection=conn_type,
                        battery_percent=pct,
                        status=status,
                        protocol="SteelSeries HID",
                        vid=group.vid,
                        pid=group.pid,
                        is_online=True,
                        last_updated=datetime.now(),
                    )
                ]
        except Exception:
            return []
