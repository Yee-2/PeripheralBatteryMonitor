"""Razer 90-byte HID Feature Report battery protocol handler."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Optional

from src.backends.base import HidProtocolHandler, PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.brands import classify_device
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo

RAZER_VID = 0x1532

# Known Razer 2.4GHz HyperSpeed / wireless dongle PIDs
RAZER_DONGLE_PIDS: set[int] = {
    0x007B,  # Viper Ultimate Dongle
    0x007D,  # DeathAdder V2 Pro Dongle
    0x0088,  # Basilisk Ultimate Dongle
    0x008C,  # Naga Pro Dongle
    0x008F,  # DeathAdder V2 Pro Dongle
    0x0091,  # Orochi V2 Dongle
    0x009B,  # Basilisk V3 Pro / HyperPolling Dongle
    0x00A6,  # Viper V2 Pro Dongle
    0x00B3,  # HyperPolling Wireless Dongle
    0x00B7,  # DeathAdder V3 Pro Dongle
    0x00C0,  # Viper V3 Pro Dongle
    0x00C3,  # Cobra Pro Dongle
    0x00C5,  # Basilisk V3 X HyperSpeed
    0x0259,  # BlackWidow V3 Pro Dongle
    0x0271,  # BlackWidow V3 Mini HyperSpeed Dongle
    0x0297,  # DeathStalker V2 Pro Dongle
    0x0299,  # DeathStalker V2 Pro TKL Dongle
    0x02A5,  # BlackWidow V4 Pro 75% Dongle
}


def compute_razer_crc(report90: bytes | bytearray) -> int:
    """Compute Razer 90-byte report CRC (XOR of bytes 2..87 inclusive)."""
    crc = 0
    for b in report90[2:88]:
        crc ^= b
    return crc & 0xFF


def build_razer_report(
    tx_id: int,
    cmd_class: int,
    cmd_id: int,
    data_size: int = 0x02,
    args: bytes | list[int] = b"",
) -> bytes:
    """Build a 90-byte Razer HID command packet."""
    pkt = bytearray(90)
    pkt[0] = 0x00
    pkt[1] = tx_id & 0xFF
    pkt[5] = data_size & 0xFF
    pkt[6] = cmd_class & 0xFF
    pkt[7] = cmd_id & 0xFF
    raw_args = bytes(args)[:80]
    pkt[8 : 8 + len(raw_args)] = raw_args
    pkt[88] = compute_razer_crc(pkt)
    pkt[89] = 0x00
    return bytes(pkt)


def _strip_leading_rid(raw: bytes) -> Optional[bytes]:
    if len(raw) == 91 and raw[0] == 0x00:
        return raw[1:]
    if len(raw) >= 90:
        return raw[:90]
    return None


def parse_razer_battery_response(raw: bytes) -> Optional[int]:
    """Parse Razer 0x07/0x80 battery level response -> percentage 0..100."""
    pkt = _strip_leading_rid(raw)
    if pkt is None:
        return None
    if pkt[0] != 0x02 or pkt[6] != 0x07 or pkt[7] != 0x80:
        return None
    raw_level = pkt[9] if pkt[9] != 0 or pkt[8] == 0 else pkt[8]
    return max(0, min(100, round((raw_level * 100) / 255.0)))


def parse_razer_charging_response(raw: bytes) -> Optional[bool]:
    """Parse Razer 0x07/0x84 charging status response."""
    pkt = _strip_leading_rid(raw)
    if pkt is None:
        return None
    if pkt[0] != 0x02 or pkt[6] != 0x07 or pkt[7] != 0x84:
        return None
    return bool(pkt[9] == 0x01 or pkt[8] == 0x01)


class RazerHidProtocol(HidProtocolHandler):
    """Queries Razer wireless & wired devices via 90-byte HID feature reports."""

    name = "Razer HID"
    priority = 15

    def can_handle(self, group: PhysicalHidGroup) -> bool:
        if group.vid != RAZER_VID:
            return False
        return any(n.feat_len in (90, 91) for n in group.nodes)

    def _feature_xfer(
        self, conn: HidConnection, pkt90: bytes, feat_len: int
    ) -> Optional[bytes]:
        payload = (b"\x00" + pkt90) if feat_len == 91 else pkt90
        if not conn.set_feature(payload, length=feat_len):
            return None
        time.sleep(0.035)
        return conn.get_feature(0x00, length=feat_len)

    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        feat_nodes = sorted(
            [n for n in group.nodes if n.feat_len in (90, 91)],
            key=lambda n: (n.interface_num if n.interface_num is not None else 99, -n.usage_page),
        )
        if not feat_nodes:
            return []

        if group.is_bluetooth:
            conn_type = ConnectionType.BLUETOOTH
        elif group.pid in RAZER_DONGLE_PIDS or "dongle" in group.product.lower() or "receiver" in group.product.lower():
            conn_type = ConnectionType.WIRELESS_24G
        else:
            conn_type = ConnectionType.WIRED

        for node in feat_nodes:
            try:
                with HidConnection(node) as conn:
                    for tx_id in (0x1F, 0x3F, 0x9F, 0xFF):
                        bat_req = build_razer_report(tx_id, 0x07, 0x80, 0x02)
                        bat_resp = self._feature_xfer(conn, bat_req, node.feat_len)
                        pct = parse_razer_battery_response(bat_resp) if bat_resp else None
                        if pct is None:
                            continue

                        chg_req = build_razer_report(tx_id, 0x07, 0x84, 0x02)
                        chg_resp = self._feature_xfer(conn, chg_req, node.feat_len)
                        is_chg = parse_razer_charging_response(chg_resp) if chg_resp else False

                        if pct == 100 and is_chg:
                            status = BatteryStatus.FULL
                        elif is_chg or conn_type == ConnectionType.WIRED:
                            status = BatteryStatus.CHARGING if pct < 100 else BatteryStatus.FULL
                        else:
                            status = BatteryStatus.DISCHARGING

                        name = group.best_name("Razer Wireless Device")
                        category = classify_device(name=name, hid_usages=group.all_usages())
                        return [
                            DeviceInfo(
                                device_id=f"usb:{group.container_key}",
                                name=name,
                                brand="Razer",
                                category=category,
                                connection=conn_type,
                                battery_percent=pct,
                                status=status,
                                protocol="Razer HID (90B)",
                                vid=group.vid,
                                pid=group.pid,
                                is_online=True,
                                last_updated=datetime.now(),
                            )
                        ]
            except Exception:
                continue
        return []
