"""MCHOSE wireless headset (V9 Pro / X9) M-HUB HID protocol handler."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.backends.base import HidProtocolHandler, PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo

MCHOSE_HEADSET_IDS: set[tuple[int, int]] = {
    (0x291D, 0x385D),  # MCHOSE V9 PRO
    (0x3837, 0x6045),  # MCHOSE X9
}

REPORT_ID_STATUS = 0x55
MSG_TYPE_VALUE = 0x65
QUERY_BATTERY = 0x01
FIELD_BATTERY = 0x02
REPORT_LEN = 64


def build_mchose_battery_query() -> bytes:
    """Build 64-byte M-HUB status query report (Report ID 0x55)."""
    pkt = bytearray(REPORT_LEN)
    pkt[0] = REPORT_ID_STATUS
    pkt[1] = MSG_TYPE_VALUE
    pkt[2] = QUERY_BATTERY
    return bytes(pkt)


def parse_mchose_battery_response(resp: bytes) -> Optional[int]:
    """Parse 64-byte M-HUB battery response -> percentage 0..100."""
    if len(resp) < 4:
        return None
    if resp[0] != REPORT_ID_STATUS or resp[1] != MSG_TYPE_VALUE or resp[3] != FIELD_BATTERY:
        return None
    pct = resp[2]
    if 0 <= pct <= 100:
        return int(pct)
    return None


class MchoseHeadsetProtocol(HidProtocolHandler):
    """Queries MCHOSE V9 Pro / X9 wireless headsets via 0xFF90 Report 0x55."""

    name = "MCHOSE M-HUB Headset"
    priority = 12

    def can_handle(self, group: PhysicalHidGroup) -> bool:
        if (group.vid, group.pid) in MCHOSE_HEADSET_IDS:
            return bool(group.find_nodes(usage_page=0xFF90, min_out_len=64))
        if "mchose" in group.product.lower() and group.find_nodes(usage_page=0xFF90, min_out_len=64):
            return True
        return False

    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        nodes = group.find_nodes(usage_page=0xFF90, min_out_len=64)
        if not nodes:
            return []

        req = build_mchose_battery_query()
        for node in nodes:
            try:
                with HidConnection(node) as conn:
                    conn.drain(8)
                    resp = conn.write_read(
                        req,
                        timeout_ms=800,
                        match_fn=lambda d: parse_mchose_battery_response(d) is not None,
                    )
                    pct = parse_mchose_battery_response(resp) if resp else None
                    if pct is None:
                        continue

                    status = BatteryStatus.FULL if pct == 100 else BatteryStatus.DISCHARGING
                    name = group.best_name("MCHOSE V9 PRO")
                    return [
                        DeviceInfo(
                            device_id=f"usb:{group.container_key}",
                            name=name,
                            brand="MCHOSE",
                            category=DeviceCategory.HEADSET,
                            connection=ConnectionType.WIRELESS_24G,
                            battery_percent=pct,
                            status=status,
                            protocol="MCHOSE M-HUB (0xFF90)",
                            vid=group.vid,
                            pid=group.pid,
                            is_online=True,
                            last_updated=datetime.now(),
                        )
                    ]
            except Exception:
                continue
        return []
