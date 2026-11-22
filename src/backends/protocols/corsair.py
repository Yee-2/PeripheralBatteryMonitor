"""Corsair VOID / Virtuoso / HS80 / Bragi HID battery protocol handler."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.backends.base import HidProtocolHandler, PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.brands import classify_device
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo

CORSAIR_VID = 0x1B1C

CORSAIR_VOID_PIDS: set[int] = {
    0x1B1C,
    0x1B27,
    0x0A14,
    0x0A16,
    0x0A17,
    0x0A1D,
    0x0A1A,
    0x1B2A,
    0x1B23,
    0x1B29,
    0x0A55,
    0x0A51,
    0x0A52,
    0x0A38,
    0x0A4F,
    0x0A2B,
    0x0A75,
    0x0A56,
}

CORSAIR_BRAGI_WIRED_PIDS = {0x0A62, 0x0A3D}
CORSAIR_BRAGI_WIRELESS_PIDS = {0x0A64, 0x0A3E}
CORSAIR_V2_WIRELESS_PIDS = {0x2A08, 0x2A02, 0x0A97}


def parse_corsair_void_battery(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    """Parse Corsair VOID 0xC9 0x64 5-byte response."""
    if len(resp) < 5:
        return None
    status_byte = resp[4]
    if status_byte == 0:
        return None
    pct = max(0, min(100, int(resp[2] & 0x7F)))
    if status_byte in (4, 5):
        status = BatteryStatus.FULL if pct == 100 else BatteryStatus.CHARGING
    else:
        status = BatteryStatus.DISCHARGING
    return pct, status


def build_bragi_read_prop(target: int, prop_id: int, report_id: int = 0x02, size: int = 64) -> bytes:
    """Build Corsair Bragi GET property request (0x0F battery level, 0x10 charge state)."""
    pkt = bytearray(size)
    pkt[0] = report_id
    pkt[1] = target
    pkt[2] = 0x02  # BRAGI_GET
    pkt[3] = prop_id
    return bytes(pkt)


def parse_bragi_prop_reply(
    resp: bytes, expected_cmd: int = 0x02, reply_rid: int = 0x01
) -> Optional[int]:
    """Parse Corsair Bragi 64-byte property response -> uint32 value."""
    if len(resp) < 8:
        return None
    if resp[0] != reply_rid or resp[2] != expected_cmd or resp[3] != 0x00:
        return None
    return int.from_bytes(resp[4:8], "little")


def parse_corsair_v2_battery(resp: bytes) -> Optional[int]:
    """Parse Corsair VOID V2 / HS80 Max / Virtuoso Max (0..1000 tenths of percent)."""
    if len(resp) < 6:
        return None
    raw = resp[4] | (resp[5] << 8)
    if raw > 1000:
        return None
    return max(0, min(100, round(raw / 10.0)))


class CorsairHidProtocol(HidProtocolHandler):
    """Queries Corsair VOID / Virtuoso / HS80 headsets and Slipstream devices."""

    name = "Corsair HID"
    priority = 22

    def can_handle(self, group: PhysicalHidGroup) -> bool:
        if group.vid != CORSAIR_VID:
            return False
        if group.pid in (
            CORSAIR_VOID_PIDS
            | CORSAIR_BRAGI_WIRED_PIDS
            | CORSAIR_BRAGI_WIRELESS_PIDS
            | CORSAIR_V2_WIRELESS_PIDS
        ):
            return True
        return bool(group.find_nodes(usage_page=0xFFC5) or group.find_nodes(usage_page=0xFF42))

    def _query_void(self, group: PhysicalHidGroup) -> Optional[DeviceInfo]:
        nodes = group.find_nodes(usage_page=0xFFC5) or group.find_nodes(interface_num=3)
        for node in nodes:
            try:
                with HidConnection(node) as conn:
                    conn.drain(8)
                    resp = conn.write_read(bytes([0xC9, 0x64]), timeout_ms=600)
                    parsed = parse_corsair_void_battery(resp) if resp else None
                    if not parsed:
                        continue
                    pct, status = parsed
                    name = group.best_name("Corsair VOID Headset")
                    return DeviceInfo(
                        device_id=f"usb:{group.container_key}",
                        name=name,
                        brand="Corsair",
                        category=DeviceCategory.HEADSET,
                        connection=ConnectionType.WIRELESS_24G,
                        battery_percent=pct,
                        status=status,
                        protocol="Corsair VOID HID",
                        vid=group.vid,
                        pid=group.pid,
                        is_online=True,
                        last_updated=datetime.now(),
                    )
            except Exception:
                continue
        return None

    def _query_bragi(self, group: PhysicalHidGroup) -> Optional[DeviceInfo]:
        nodes = group.find_nodes(usage_page=0xFF42) or group.find_nodes(interface_num=3)
        for node in nodes:
            try:
                with HidConnection(node) as conn:
                    conn.drain(12)
                    for target, reply_src in ((0x09, 0x01), (0x08, 0x00)):
                        req_lvl = build_bragi_read_prop(target, 0x0F, size=max(64, node.out_len or 64))
                        resp_lvl = conn.write_read(
                            req_lvl,
                            timeout_ms=500,
                            match_fn=lambda d: len(d) >= 8 and d[0] == 0x01 and d[1] == reply_src and d[2] == 0x02,
                        )
                        val = parse_bragi_prop_reply(resp_lvl) if resp_lvl else None
                        if val is None or val > 1000:
                            continue
                        pct = max(0, min(100, round(val / 10.0)))

                        req_chg = build_bragi_read_prop(target, 0x10, size=max(64, node.out_len or 64))
                        resp_chg = conn.write_read(
                            req_chg,
                            timeout_ms=400,
                            match_fn=lambda d: len(d) >= 8 and d[0] == 0x01 and d[1] == reply_src and d[2] == 0x02,
                        )
                        chg_val = parse_bragi_prop_reply(resp_chg) if resp_chg else 0
                        status = (
                            BatteryStatus.FULL
                            if (chg_val == 1 and pct == 100)
                            else (BatteryStatus.CHARGING if chg_val == 1 else BatteryStatus.DISCHARGING)
                        )
                        name = group.best_name("Corsair Bragi Device")
                        conn_type = (
                            ConnectionType.WIRED
                            if group.pid in CORSAIR_BRAGI_WIRED_PIDS
                            else ConnectionType.WIRELESS_24G
                        )
                        cat = classify_device(
                            name=name, hid_usages=group.all_usages(), protocol_hint=DeviceCategory.HEADSET
                        )
                        return DeviceInfo(
                            device_id=f"usb:{group.container_key}",
                            name=name,
                            brand="Corsair",
                            category=cat,
                            connection=conn_type,
                            battery_percent=pct,
                            status=status,
                            protocol="Corsair Bragi HID",
                            vid=group.vid,
                            pid=group.pid,
                            is_online=True,
                            last_updated=datetime.now(),
                        )
            except Exception:
                continue
        return None

    def _query_v2_wireless(self, group: PhysicalHidGroup) -> Optional[DeviceInfo]:
        nodes = group.find_nodes(interface_num=4) or [
            n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len >= 16
        ]
        for node in nodes:
            try:
                with HidConnection(node) as conn:
                    conn.drain(8)
                    req = bytearray(max(64, node.out_len or 64))
                    req[0] = 0x00
                    req[1] = 0x02
                    req[2] = 0x09  # HEADSET_ENDPOINT
                    req[3] = 0x02
                    req[4] = 0x0F
                    resp = conn.write_read(bytes(req), timeout_ms=500)
                    pct = parse_corsair_v2_battery(resp) if resp else None
                    if pct is None:
                        continue
                    name = group.best_name("Corsair Wireless Headset")
                    return DeviceInfo(
                        device_id=f"usb:{group.container_key}",
                        name=name,
                        brand="Corsair",
                        category=DeviceCategory.HEADSET,
                        connection=ConnectionType.WIRELESS_24G,
                        battery_percent=pct,
                        status=BatteryStatus.FULL if pct == 100 else BatteryStatus.DISCHARGING,
                        protocol="Corsair V2 Wireless",
                        vid=group.vid,
                        pid=group.pid,
                        is_online=True,
                        last_updated=datetime.now(),
                    )
            except Exception:
                continue
        return None

    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        if group.pid in CORSAIR_VOID_PIDS or group.find_nodes(usage_page=0xFFC5):
            dev = self._query_void(group)
            if dev:
                return [dev]
        if group.pid in CORSAIR_V2_WIRELESS_PIDS:
            dev = self._query_v2_wireless(group)
            if dev:
                return [dev]
        if group.pid in (CORSAIR_BRAGI_WIRED_PIDS | CORSAIR_BRAGI_WIRELESS_PIDS) or group.find_nodes(usage_page=0xFF42):
            dev = self._query_bragi(group)
            if dev:
                return [dev]
        return []
