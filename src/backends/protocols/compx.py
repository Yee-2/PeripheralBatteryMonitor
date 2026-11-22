"""CompX CX52850 / Nordic 2.4G 17-byte HID protocol (VGN / VXE / ATK / Rapoo / Dareu / MCHOSE mice)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.backends.base import HidProtocolHandler, PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.brands import classify_device, detect_brand
from src.models import BatteryStatus, ConnectionType, DeviceInfo

COMPX_VIDS: set[int] = {
    0x3554,  # VGN / ATK / Lamzu / CompX
    0x373B,  # ATK / VXE
    0x248A,  # CompX / VXE
    0x3710,  # Pulsar / CompX
    0x24AE,  # Rapoo
    0x260D,  # Dareu
    0x594D,  # Kysona / Attack Shark
    0x3367,  # Endgame Gear
    0x1D57,  # Delux
    0x0C45,  # Ajazz (wireless mice using CompX variants)
    0x291D,  # MCHOSE mouse variants
    0x3837,  # MCHOSE mouse variants
}


def compute_compx_checksum(buf16: bytes | bytearray) -> int:
    """Compute CompX 17-byte packet checksum: (0x55 - sum(bytes[0..15])) & 0xFF."""
    return (0x55 - sum(buf16[:16])) & 0xFF


def build_compx_battery_query(report_len: int = 17) -> bytes:
    """Build 17-byte (or 65-byte) CompX battery query packet (Report ID 0x08, cmd 0x04)."""
    length = max(17, report_len)
    pkt = bytearray(length)
    pkt[0] = 0x08
    pkt[1] = 0x04
    pkt[16] = compute_compx_checksum(pkt)
    return bytes(pkt)


def parse_compx_battery_response(
    resp: bytes,
) -> Optional[tuple[int, BatteryStatus, Optional[int]]]:
    """Parse CompX 0x08 0x04 battery response -> (percent, status, voltage_mv)."""
    if len(resp) < 8:
        return None
    if resp[0] != 0x08 or resp[1] != 0x04:
        return None
    # resp[5] == 0x00 means wireless device is offline/sleeping; 0x02 or 0x01 means online
    if resp[5] == 0x00:
        return None
    pct = resp[6]
    if not (0 <= pct <= 100):
        return None
    chg_flag = resp[7]
    if chg_flag == 1:
        status = BatteryStatus.FULL if pct == 100 else BatteryStatus.CHARGING
    else:
        status = BatteryStatus.DISCHARGING

    mv: Optional[int] = None
    if len(resp) >= 10:
        raw_mv = (resp[8] << 8) | resp[9]
        if 2500 <= raw_mv <= 4600:
            mv = raw_mv

    return int(pct), status, mv


class CompxHidProtocol(HidProtocolHandler):
    """Queries CompX CX52850 / Nordic 2.4G wireless mice & keyboards."""

    name = "CompX 2.4G HID"
    priority = 25

    def can_handle(self, group: PhysicalHidGroup) -> bool:
        has_17 = any(
            n.usage_page >= 0xFF00 and n.out_len in (17, 65) and n.in_len in (17, 65)
            for n in group.nodes
        )
        if not has_17:
            return False
        if group.vid in COMPX_VIDS:
            return True
        # Also match generic vendor 17-byte UP=0xFF02 devices (typical CX52850 descriptor)
        return any(n.usage_page == 0xFF02 and n.out_len == 17 and n.in_len == 17 for n in group.nodes)

    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        candidates = sorted(
            [n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len in (17, 65) and n.in_len >= 17],
            key=lambda n: (0 if n.usage_page == 0xFF02 else 1, 0 if n.out_len == 17 else 1),
        )
        if not candidates:
            return []

        for node in candidates:
            req = build_compx_battery_query(node.out_len)
            try:
                with HidConnection(node) as conn:
                    conn.drain(8)
                    resp = conn.write_read(
                        req,
                        timeout_ms=600,
                        match_fn=lambda d: len(d) >= 8 and d[0] == 0x08 and d[1] == 0x04,
                    )
                    parsed = parse_compx_battery_response(resp) if resp else None
                    if not parsed:
                        continue

                    pct, status, mv = parsed
                    name = group.best_name("2.4G Wireless Mouse")
                    brand = detect_brand(vid=group.vid, manufacturer=group.manufacturer, product_name=name)
                    category = classify_device(name=name, hid_usages=group.all_usages())
                    conn_type = (
                        ConnectionType.BLUETOOTH
                        if group.is_bluetooth
                        else (
                            ConnectionType.WIRED
                            if ("wired" in name.lower() and "wireless" not in name.lower())
                            else ConnectionType.WIRELESS_24G
                        )
                    )

                    return [
                        DeviceInfo(
                            device_id=f"usb:{group.container_key}",
                            name=name,
                            brand=brand,
                            category=category,
                            connection=conn_type,
                            battery_percent=pct,
                            status=status,
                            voltage_mv=mv,
                            protocol="CompX / Nordic 2.4G",
                            vid=group.vid,
                            pid=group.pid,
                            is_online=True,
                            last_updated=datetime.now(),
                        )
                    ]
            except Exception:
                continue
        return []
