"""ASUS ROG wireless mouse & keyboard HID battery protocol handler."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.backends.base import HidProtocolHandler, PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.brands import classify_device
from src.models import BatteryStatus, ConnectionType, DeviceInfo

ASUS_VID = 0x0B05


def build_asus_rog_battery_query(report_len: int = 65) -> bytes:
    """Build ASUS ROG 65-byte battery query ([0x00, 0x12, 0x07, ...])."""
    pkt = bytearray(max(65, report_len))
    pkt[0] = 0x00
    pkt[1] = 0x12
    pkt[2] = 0x07
    return bytes(pkt)


def parse_asus_rog_battery_response(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    """Parse ASUS ROG battery response -> (percent, status)."""
    if len(resp) < 6:
        return None
    if resp[0] == 0x00 and resp[1] == 0x12 and resp[2] == 0x07:
        pct = resp[5]
        chg_byte = resp[4]
    elif resp[0] == 0x12 and resp[1] == 0x07:
        pct = resp[4]
        chg_byte = resp[3]
    else:
        return None
    if not (0 <= pct <= 100):
        return None
    if chg_byte == 0x01:
        status = BatteryStatus.FULL if pct == 100 else BatteryStatus.CHARGING
    else:
        status = BatteryStatus.DISCHARGING
    return int(pct), status


class AsusRogHidProtocol(HidProtocolHandler):
    """Queries ASUS ROG wireless mice, keyboards, and Omni receivers."""

    name = "ASUS ROG HID"
    priority = 26

    def can_handle(self, group: PhysicalHidGroup) -> bool:
        if group.vid != ASUS_VID:
            return False
        return any(n.usage_page >= 0xFF00 and n.out_len >= 64 and n.in_len >= 64 for n in group.nodes)

    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        nodes = sorted(
            [n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len >= 64 and n.in_len >= 64],
            key=lambda n: (n.interface_num if n.interface_num is not None else 99),
        )
        for node in nodes:
            try:
                with HidConnection(node) as conn:
                    conn.drain(8)
                    req = build_asus_rog_battery_query(node.out_len)
                    resp = conn.write_read(
                        req,
                        timeout_ms=600,
                        match_fn=lambda d: parse_asus_rog_battery_response(d) is not None,
                    )
                    parsed = parse_asus_rog_battery_response(resp) if resp else None
                    if not parsed:
                        continue
                    pct, status = parsed
                    name = group.best_name("ASUS ROG Wireless Device")
                    conn_type = (
                        ConnectionType.BLUETOOTH
                        if group.is_bluetooth
                        else (
                            ConnectionType.WIRELESS_24G
                            if ("omni" in name.lower() or "wireless" in name.lower() or "dongle" in name.lower() or "receiver" in name.lower())
                            else ConnectionType.WIRED
                        )
                    )
                    cat = classify_device(name=name, hid_usages=group.all_usages())
                    return [
                        DeviceInfo(
                            device_id=f"usb:{group.container_key}",
                            name=name,
                            brand="ASUS ROG",
                            category=cat,
                            connection=conn_type,
                            battery_percent=pct,
                            status=status,
                            protocol="ASUS ROG HID",
                            vid=group.vid,
                            pid=group.pid,
                            is_online=True,
                            last_updated=datetime.now(),
                        )
                    ]
            except Exception:
                continue
        return []
