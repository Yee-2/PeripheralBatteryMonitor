"""HyperX Cloud Flight / Cloud II Wireless / Cloud Alpha / Cloud III HID protocol."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.backends.base import HidProtocolHandler, PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo

HYPERX_KINGSTON_VID = 0x0951
HYPERX_HP_VID = 0x03F0

CLOUD_FLIGHT_PIDS = {0x16C4, 0x1723}
CLOUD_2_WIRELESS_PIDS = {0x1718, 0x0696, 0x018B}
CLOUD_ALPHA_WIRELESS_PIDS = {0x098D, 0x0B92}  # Cloud Alpha Wireless / Cloud III Wireless variants


def estimate_cloud_flight_percent(mv: int) -> int:
    """Estimate Cloud Flight battery percentage from millivolts."""
    if mv >= 4120:
        return 100
    if mv <= 3450:
        return 0
    return max(0, min(100, round(((mv - 3450) * 100.0) / (4120 - 3450))))


def parse_cloud_flight_battery(resp: bytes) -> Optional[tuple[int, BatteryStatus, int]]:
    """Parse Cloud Flight 15/20-byte response -> (pct, status, mv)."""
    if len(resp) not in (15, 20) and len(resp) < 5:
        return None
    if len(resp) >= 5:
        # Voltage in bytes 3..4 big endian or 1..2 depending on revision; check plausible range
        candidates = [(resp[3] << 8) | resp[4]]
        if len(resp) >= 3:
            candidates.append((resp[1] << 8) | resp[2])
        mv = next((v for v in candidates if 2800 <= v <= 4600), None)
        if mv is None:
            return None
        if mv > 0x100B:  # 4107 mV threshold indicates USB charging
            return 100, BatteryStatus.CHARGING, mv
        return estimate_cloud_flight_percent(mv), BatteryStatus.DISCHARGING, mv
    return None


def parse_cloud_2_wireless_level(resp: bytes) -> Optional[tuple[int, Optional[int]]]:
    """Parse Cloud II Wireless 20-byte level reply ([0x06, 0xFF, 0xBB, 0x02, ...])."""
    if len(resp) < 8:
        return None
    if resp[0] != 0x06 or resp[1] != 0xFF or resp[2] != 0xBB or resp[3] != 0x02:
        return None
    pct = resp[7]
    if not (0 <= pct <= 100):
        return None
    mv = (resp[5] << 8) | resp[6]
    return int(pct), (mv if 2500 <= mv <= 4500 else None)


def parse_cloud_2_wireless_charging(resp: bytes) -> Optional[bool]:
    """Parse Cloud II Wireless charging reply ([0x06, 0xFF, 0xBB, 0x03, flag, ...])."""
    if len(resp) < 5:
        return None
    if resp[0] != 0x06 or resp[1] != 0xFF or resp[2] != 0xBB or resp[3] != 0x03:
        return None
    return resp[4] == 1


def parse_cloud_alpha_reply(resp: bytes, expected_cmd: int) -> Optional[int]:
    """Parse HyperX 0x21 0xBB <cmd> response -> resp[3]."""
    if len(resp) < 4:
        return None
    if resp[0] == 0x21 and resp[1] == 0xBB and resp[2] == expected_cmd:
        return int(resp[3])
    return None


class HyperxHidProtocol(HidProtocolHandler):
    """Queries HyperX wireless headsets (Cloud Flight / Cloud II / Cloud Alpha / Cloud III)."""

    name = "HyperX HID"
    priority = 24

    def can_handle(self, group: PhysicalHidGroup) -> bool:
        if group.vid == HYPERX_KINGSTON_VID:
            return group.pid in (CLOUD_FLIGHT_PIDS | CLOUD_2_WIRELESS_PIDS)
        if group.vid == HYPERX_HP_VID:
            if group.pid in (CLOUD_2_WIRELESS_PIDS | CLOUD_ALPHA_WIRELESS_PIDS):
                return True
            if "hyperx" in group.product.lower() or "cloud" in group.product.lower():
                return any(n.usage_page >= 0xFF00 and n.out_len >= 20 for n in group.nodes)
        return False

    def _query_cloud_flight(self, group: PhysicalHidGroup) -> Optional[DeviceInfo]:
        nodes = [n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len >= 20] or [
            n for n in group.nodes if n.out_len >= 20
        ]
        req = bytes([0x21, 0xFF, 0x05]) + bytes(17)
        for node in nodes:
            try:
                with HidConnection(node) as conn:
                    conn.drain(6)
                    resp = conn.write_read(req, timeout_ms=700)
                    parsed = parse_cloud_flight_battery(resp) if resp else None
                    if not parsed:
                        continue
                    pct, status, mv = parsed
                    return DeviceInfo(
                        device_id=f"usb:{group.container_key}",
                        name=group.best_name("HyperX Cloud Flight"),
                        brand="HyperX",
                        category=DeviceCategory.HEADSET,
                        connection=ConnectionType.WIRELESS_24G,
                        battery_percent=pct,
                        status=status,
                        voltage_mv=mv,
                        protocol="HyperX Cloud Flight",
                        vid=group.vid,
                        pid=group.pid,
                        is_online=True,
                        last_updated=datetime.now(),
                    )
            except Exception:
                continue
        return None

    def _query_cloud_2(self, group: PhysicalHidGroup) -> Optional[DeviceInfo]:
        nodes = group.find_nodes(usage_page=0xFF90) or [
            n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len >= 20
        ]
        for node in nodes:
            try:
                with HidConnection(node) as conn:
                    conn.drain(8)
                    req_lvl = bytes([0x06, 0xFF, 0xBB, 0x02]) + bytes(max(0, (node.out_len or 52) - 4))
                    resp_lvl = conn.write_read(
                        req_lvl,
                        timeout_ms=800,
                        match_fn=lambda d: parse_cloud_2_wireless_level(d) is not None,
                    )
                    parsed = parse_cloud_2_wireless_level(resp_lvl) if resp_lvl else None
                    if not parsed:
                        continue
                    pct, mv = parsed

                    req_chg = bytes([0x06, 0xFF, 0xBB, 0x03]) + bytes(max(0, (node.out_len or 52) - 4))
                    resp_chg = conn.write_read(
                        req_chg,
                        timeout_ms=500,
                        match_fn=lambda d: parse_cloud_2_wireless_charging(d) is not None,
                    )
                    is_chg = parse_cloud_2_wireless_charging(resp_chg) if resp_chg else False
                    status = (
                        BatteryStatus.FULL
                        if (is_chg and pct == 100)
                        else (BatteryStatus.CHARGING if is_chg else BatteryStatus.DISCHARGING)
                    )
                    return DeviceInfo(
                        device_id=f"usb:{group.container_key}",
                        name=group.best_name("HyperX Cloud II Wireless"),
                        brand="HyperX",
                        category=DeviceCategory.HEADSET,
                        connection=ConnectionType.WIRELESS_24G,
                        battery_percent=pct,
                        status=status,
                        voltage_mv=mv,
                        protocol="HyperX Cloud II HID",
                        vid=group.vid,
                        pid=group.pid,
                        is_online=True,
                        last_updated=datetime.now(),
                    )
            except Exception:
                continue
        return None

    def _query_cloud_alpha(self, group: PhysicalHidGroup) -> Optional[DeviceInfo]:
        nodes = [n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len >= 20] or [
            n for n in group.nodes if n.out_len >= 20
        ]
        for node in nodes:
            try:
                with HidConnection(node) as conn:
                    conn.drain(8)
                    size = max(31, node.out_len or 31)
                    # Check connection (0x03)
                    r_conn = conn.write_read(bytes([0x21, 0xBB, 0x03]) + bytes(size - 3), timeout_ms=500)
                    cval = parse_cloud_alpha_reply(r_conn, 0x03) if r_conn else None
                    if cval == 0x01:
                        continue

                    r_chg = conn.write_read(bytes([0x21, 0xBB, 0x0C]) + bytes(size - 3), timeout_ms=500)
                    chg_val = parse_cloud_alpha_reply(r_chg, 0x0C) if r_chg else 0
                    is_chg = chg_val == 0x01

                    r_bat = conn.write_read(bytes([0x21, 0xBB, 0x0B]) + bytes(size - 3), timeout_ms=600)
                    pct = parse_cloud_alpha_reply(r_bat, 0x0B) if r_bat else None
                    if pct is None or not (0 <= pct <= 100):
                        continue

                    status = (
                        BatteryStatus.FULL
                        if (is_chg and pct == 100)
                        else (BatteryStatus.CHARGING if is_chg else BatteryStatus.DISCHARGING)
                    )
                    return DeviceInfo(
                        device_id=f"usb:{group.container_key}",
                        name=group.best_name("HyperX Cloud Alpha Wireless"),
                        brand="HyperX",
                        category=DeviceCategory.HEADSET,
                        connection=ConnectionType.WIRELESS_24G,
                        battery_percent=pct,
                        status=status,
                        protocol="HyperX Cloud Alpha HID",
                        vid=group.vid,
                        pid=group.pid,
                        is_online=True,
                        last_updated=datetime.now(),
                    )
            except Exception:
                continue
        return None

    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        if group.pid in CLOUD_FLIGHT_PIDS:
            dev = self._query_cloud_flight(group)
            return [dev] if dev else []
        if group.pid in CLOUD_2_WIRELESS_PIDS:
            dev = self._query_cloud_2(group)
            return [dev] if dev else []
        dev = self._query_cloud_alpha(group)
        if dev:
            return [dev]
        dev = self._query_cloud_2(group)
        return [dev] if dev else []
