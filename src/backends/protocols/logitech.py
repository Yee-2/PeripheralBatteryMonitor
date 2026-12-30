"""Logitech HID++ 2.0 / 1.0 battery protocol handler (LIGHTSPEED / Bolt / Unifying / Wired / BT)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.backends.base import HidProtocolHandler, PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.brands import classify_device
from src.models import (
    BatteryStatus,
    ConnectionType,
    DeviceCategory,
    DeviceInfo,
    HidDeviceNode,
)

LOGITECH_VID = 0x046D
HIDPP_SHORT_REPORT = 0x10
HIDPP_LONG_REPORT = 0x11
SW_ID = 0x0A

# Feature IDs (HID++ 2.0)
FEAT_ROOT = 0x0000
FEAT_DEVICE_NAME_TYPE = 0x0005
FEAT_BATTERY_STATUS = 0x1000
FEAT_BATTERY_VOLTAGE = 0x1001
FEAT_BATTERY_LEVEL = 0x1002
FEAT_UNIFIED_BATTERY = 0x1004

# Receiver Product IDs
UNIFYING_BOLT_PIDS = {0xC52B, 0xC532, 0xC548}
LIGHTSPEED_RECEIVER_PIDS = {
    0xC539,
    0xC53A,
    0xC53D,
    0xC53F,
    0xC541,
    0xC545,
    0xC547,
    0xC54D,
    0xC551,
}

# Li-Po discharge voltage -> percentage LUT (descending voltage mV)
_LIPO_VOLTAGE_CURVE: list[tuple[int, int]] = [
    (4200, 100),
    (4150, 95),
    (4110, 90),
    (4080, 85),
    (4020, 80),
    (3980, 75),
    (3950, 70),
    (3910, 65),
    (3870, 60),
    (3840, 55),
    (3820, 50),
    (3800, 45),
    (3790, 40),
    (3770, 35),
    (3750, 30),
    (3730, 25),
    (3710, 20),
    (3690, 15),
    (3660, 10),
    (3610, 5),
    (3500, 1),
    (3400, 0),
]

_LOGI_TYPE_TO_CATEGORY: dict[int, DeviceCategory] = {
    0: DeviceCategory.KEYBOARD,
    2: DeviceCategory.KEYBOARD,
    3: DeviceCategory.MOUSE,
    4: DeviceCategory.MOUSE,
    5: DeviceCategory.MOUSE,
    8: DeviceCategory.HEADSET,
}


def voltage_mv_to_percent(mv: int) -> int:
    """Convert Li-Po battery millivolts to estimated percentage (0-100)."""
    if mv >= _LIPO_VOLTAGE_CURVE[0][0]:
        return 100
    if mv <= _LIPO_VOLTAGE_CURVE[-1][0]:
        return 0
    for idx in range(len(_LIPO_VOLTAGE_CURVE) - 1):
        v_hi, p_hi = _LIPO_VOLTAGE_CURVE[idx]
        v_lo, p_lo = _LIPO_VOLTAGE_CURVE[idx + 1]
        if v_lo <= mv <= v_hi:
            ratio = (mv - v_lo) / float(v_hi - v_lo)
            return max(0, min(100, round(p_lo + ratio * (p_hi - p_lo))))
    return 0


def build_hidpp_long(
    dev_idx: int,
    feature_idx: int,
    func_id: int,
    params: bytes | list[int] = b"",
    sw_id: int = SW_ID,
) -> bytes:
    """Construct a 20-byte HID++ 2.0 long report."""
    pkt = bytearray(20)
    pkt[0] = HIDPP_LONG_REPORT
    pkt[1] = dev_idx & 0xFF
    pkt[2] = feature_idx & 0xFF
    pkt[3] = ((func_id & 0x0F) << 4) | (sw_id & 0x0F)
    raw = bytes(params)[:16]
    pkt[4 : 4 + len(raw)] = raw
    return bytes(pkt)


def build_hidpp_short(
    dev_idx: int,
    sub_id: int,
    address: int,
    params: bytes | list[int] = b"",
) -> bytes:
    """Construct a 7-byte HID++ 1.0 short report."""
    pkt = bytearray(7)
    pkt[0] = HIDPP_SHORT_REPORT
    pkt[1] = dev_idx & 0xFF
    pkt[2] = sub_id & 0xFF
    pkt[3] = address & 0xFF
    raw = bytes(params)[:3]
    pkt[4 : 4 + len(raw)] = raw
    return bytes(pkt)


def parse_unified_battery_0x1004(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    """Parse HID++ 2.0 feature 0x1004 (Unified Battery) response."""
    if len(resp) < 7:
        return None
    pct = resp[4]
    if pct > 100:
        return None
    chg_code = resp[6]
    if chg_code == 3 or (chg_code in (1, 2) and pct == 100):
        status = BatteryStatus.FULL
    elif chg_code in (1, 2, 4):
        status = BatteryStatus.CHARGING
    elif chg_code == 0:
        status = BatteryStatus.DISCHARGING
    else:
        status = BatteryStatus.UNKNOWN
    return int(pct), status


def parse_battery_status_0x1000(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    """Parse HID++ 2.0 feature 0x1000 (Battery Status) response."""
    if len(resp) < 7:
        return None
    pct = resp[4]
    if pct > 100:
        return None
    chg_code = resp[6]
    if chg_code == 3:
        status = BatteryStatus.FULL
    elif chg_code in (1, 2, 4):
        status = BatteryStatus.CHARGING
    elif chg_code == 0:
        status = BatteryStatus.DISCHARGING
    else:
        status = BatteryStatus.UNKNOWN
    return int(pct), status


def parse_battery_voltage_0x1001(resp: bytes) -> Optional[tuple[int, BatteryStatus, int]]:
    """Parse HID++ 2.0 feature 0x1001 (Battery Voltage) response -> (pct, status, mv)."""
    if len(resp) < 7:
        return None
    mv = (resp[4] << 8) | resp[5]
    if mv < 2000 or mv > 5500:
        return None
    flags = resp[6]
    low_bits = flags & 0x07
    ext_power = bool(flags & 0x80)
    if low_bits == 3:
        status = BatteryStatus.FULL
    elif ext_power or low_bits in (1, 2, 4):
        status = BatteryStatus.CHARGING
    else:
        status = BatteryStatus.DISCHARGING
    pct = voltage_mv_to_percent(mv)
    return pct, status, mv


def parse_hidpp10_battery_0x07(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    """Parse HID++ 1.0 register 0x07 (Battery Status) response."""
    if len(resp) < 7:
        return None
    level_byte = resp[4]
    chg_byte = resp[6]
    mapping = {1: 10, 3: 30, 5: 60, 7: 90}
    pct = mapping.get(level_byte)
    if pct is None:
        if 0 <= level_byte <= 100:
            pct = level_byte
        else:
            return None
    status = BatteryStatus.CHARGING if chg_byte in (0x21, 0x22, 0x25) else BatteryStatus.DISCHARGING
    if chg_byte == 0x22:
        status = BatteryStatus.FULL
        pct = 100
    return pct, status


def parse_hidpp10_mileage_0x0d(resp: bytes) -> Optional[tuple[int, BatteryStatus]]:
    """Parse HID++ 1.0 register 0x0D (Battery Mileage) response."""
    if len(resp) < 7:
        return None
    pct = resp[4]
    if pct > 100:
        return None
    state = resp[6] & 0x03
    if state == 1:
        status = BatteryStatus.CHARGING
    elif state == 2:
        status = BatteryStatus.FULL
    else:
        status = BatteryStatus.DISCHARGING
    return int(pct), status


def _is_hidpp_error(resp: bytes, expected_dev_idx: int) -> bool:
    return (
        len(resp) >= 6
        and resp[1] == expected_dev_idx
        and resp[2] in (0xFF, 0x8F)
    )


def _hidpp_xfer(
    conn: HidConnection,
    pkt: bytes,
    dev_idx: int,
    expected_feat: Optional[int] = None,
    timeout_ms: int = 350,
) -> Optional[bytes]:
    report_id = pkt[0]

    def _match(d: bytes) -> bool:
        if len(d) < 5 or d[0] != report_id or d[1] != dev_idx:
            return False
        if d[2] in (0xFF, 0x8F):
            return True
        if expected_feat is not None and d[2] != expected_feat:
            return False
        return True

    resp = conn.write_read(pkt, timeout_ms=timeout_ms, match_fn=_match, max_packets=8)
    if resp is None or _is_hidpp_error(resp, dev_idx):
        return None
    return resp


def _is_receiver_pid(pid: int) -> bool:
    return (pid & 0xFF00) == 0xC500


def _candidate_dev_indices(group: PhysicalHidGroup) -> list[int]:
    if group.is_bluetooth:
        return [0xFF, 0x01]
    if group.pid in UNIFYING_BOLT_PIDS:
        return [1, 2, 3, 4, 5, 6]
    if _is_receiver_pid(group.pid):
        return [1, 2, 3, 4]
    return [0xFF, 0x01]


class LogitechHidppProtocol(HidProtocolHandler):
    """Queries Logitech mice, keyboards, and headsets over HID++ 2.0/1.0."""

    name = "Logitech HID++"
    priority = 10

    def can_handle(self, group: PhysicalHidGroup) -> bool:
        if group.vid != LOGITECH_VID:
            return False
        return bool(group.find_nodes(usage_page=0xFF00))

    def _pick_nodes(self, group: PhysicalHidGroup) -> tuple[Optional[HidDeviceNode], Optional[HidDeviceNode]]:
        vendor_nodes = group.find_nodes(usage_page=0xFF00)
        long_node = next(
            (n for n in vendor_nodes if n.out_len == 20 or n.in_len == 20 or n.usage == 0x0002),
            None,
        )
        short_node = next(
            (n for n in vendor_nodes if n.out_len == 7 or n.in_len == 7 or n.usage == 0x0001),
            None,
        )
        return long_node, short_node

    def _query_feature_index(self, conn: HidConnection, dev_idx: int, feature_id: int) -> Optional[int]:
        req = build_hidpp_long(
            dev_idx,
            0x00,
            0x00,
            [(feature_id >> 8) & 0xFF, feature_id & 0xFF],
        )
        resp = _hidpp_xfer(conn, req, dev_idx, expected_feat=0x00, timeout_ms=300)
        if resp and len(resp) >= 5 and resp[4] != 0:
            return resp[4]
        return None

    def _query_device_name_and_type(
        self, conn: HidConnection, dev_idx: int
    ) -> tuple[Optional[str], Optional[DeviceCategory]]:
        fidx = self._query_feature_index(conn, dev_idx, FEAT_DEVICE_NAME_TYPE)
        if not fidx:
            # One quick retry in case the 2.4G peripheral was waking/busy
            fidx = self._query_feature_index(conn, dev_idx, FEAT_DEVICE_NAME_TYPE)
        if not fidx:
            return None, None

        name: Optional[str] = None
        cnt_resp = _hidpp_xfer(
            conn, build_hidpp_long(dev_idx, fidx, 0x00), dev_idx, expected_feat=fidx
        )
        if cnt_resp and len(cnt_resp) >= 5 and 0 < cnt_resp[4] <= 64:
            target_len = cnt_resp[4]
            buf = bytearray()
            offset = 0
            while len(buf) < target_len:
                part = _hidpp_xfer(
                    conn,
                    build_hidpp_long(dev_idx, fidx, 0x01, [offset]),
                    dev_idx,
                    expected_feat=fidx,
                )
                if not part or len(part) < 5:
                    break
                chunk = part[4:20]
                if not chunk:
                    break
                buf.extend(chunk)
                offset += 16
            if buf:
                raw_name = bytes(buf[:target_len]).split(b"\x00", 1)[0]
                decoded = raw_name.decode("utf-8", errors="ignore").strip()
                if decoded:
                    name = decoded

        category: Optional[DeviceCategory] = None
        type_resp = _hidpp_xfer(
            conn, build_hidpp_long(dev_idx, fidx, 0x02), dev_idx, expected_feat=fidx
        )
        if type_resp and len(type_resp) >= 5:
            category = _LOGI_TYPE_TO_CATEGORY.get(type_resp[4])

        return name, category

    def _query_hidpp20_slot(
        self, conn: HidConnection, dev_idx: int, group: PhysicalHidGroup, conn_type: ConnectionType
    ) -> Optional[DeviceInfo]:
        ping = build_hidpp_long(dev_idx, 0x00, 0x01, [0x00, 0x00, 0xAA])
        ping_resp = _hidpp_xfer(conn, ping, dev_idx, expected_feat=0x00, timeout_ms=400)
        if not ping_resp and dev_idx == 1:
            ping_resp = _hidpp_xfer(conn, ping, dev_idx, expected_feat=0x00, timeout_ms=400)
        if not ping_resp:
            return None

        name, proto_cat = self._query_device_name_and_type(conn, dev_idx)
        display_name = name or group.best_name("Logitech Wireless Device")

        pct: Optional[int] = None
        status = BatteryStatus.UNKNOWN
        mv: Optional[int] = None
        feat_used = "HID++ 2.0"

        f_unified = self._query_feature_index(conn, dev_idx, FEAT_UNIFIED_BATTERY)
        if f_unified:
            r = _hidpp_xfer(
                conn,
                build_hidpp_long(dev_idx, f_unified, 0x01),
                dev_idx,
                expected_feat=f_unified,
            )
            parsed = parse_unified_battery_0x1004(r) if r else None
            if parsed:
                pct, status = parsed
                feat_used = "HID++ 2.0 (0x1004)"

        if pct is None:
            f_status = self._query_feature_index(conn, dev_idx, FEAT_BATTERY_STATUS)
            if f_status:
                r = _hidpp_xfer(
                    conn,
                    build_hidpp_long(dev_idx, f_status, 0x00),
                    dev_idx,
                    expected_feat=f_status,
                )
                parsed = parse_battery_status_0x1000(r) if r else None
                if parsed:
                    pct, status = parsed
                    feat_used = "HID++ 2.0 (0x1000)"

        if pct is None:
            f_volt = self._query_feature_index(conn, dev_idx, FEAT_BATTERY_VOLTAGE)
            if f_volt:
                r = _hidpp_xfer(
                    conn,
                    build_hidpp_long(dev_idx, f_volt, 0x00),
                    dev_idx,
                    expected_feat=f_volt,
                )
                parsed_v = parse_battery_voltage_0x1001(r) if r else None
                if parsed_v:
                    pct, status, mv = parsed_v
                    feat_used = "HID++ 2.0 (0x1001)"

        if pct is None:
            return None

        if conn_type == ConnectionType.WIRED and status == BatteryStatus.DISCHARGING:
            status = BatteryStatus.CHARGING

        category = classify_device(
            name=display_name,
            hid_usages=group.all_usages(),
            protocol_hint=proto_cat,
        )

        return DeviceInfo(
            device_id=f"usb:{group.container_key}:slot{dev_idx}",
            name=display_name,
            brand="Logitech",
            category=category,
            connection=conn_type,
            battery_percent=pct,
            status=status,
            voltage_mv=mv,
            protocol=feat_used,
            vid=group.vid,
            pid=group.pid,
            is_online=True,
            last_updated=datetime.now(),
            extra={"slot": dev_idx},
        )

    def _query_hidpp10_slot(
        self, conn: HidConnection, dev_idx: int, group: PhysicalHidGroup, conn_type: ConnectionType
    ) -> Optional[DeviceInfo]:
        for reg, parser in ((0x0D, parse_hidpp10_mileage_0x0d), (0x07, parse_hidpp10_battery_0x07)):
            req = build_hidpp_short(dev_idx, 0x81, reg)
            resp = _hidpp_xfer(conn, req, dev_idx, expected_feat=0x81, timeout_ms=260)
            if resp:
                parsed = parser(resp)
                if parsed:
                    pct, status = parsed
                    display_name = group.best_name("Logitech Wireless Device")
                    category = classify_device(name=display_name, hid_usages=group.all_usages())
                    return DeviceInfo(
                        device_id=f"usb:{group.container_key}:slot{dev_idx}",
                        name=display_name,
                        brand="Logitech",
                        category=category,
                        connection=conn_type,
                        battery_percent=pct,
                        status=status,
                        protocol=f"HID++ 1.0 (0x{reg:02X})",
                        vid=group.vid,
                        pid=group.pid,
                        is_online=True,
                        last_updated=datetime.now(),
                        extra={"slot": dev_idx},
                    )
        return None

    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        long_node, short_node = self._pick_nodes(group)
        if group.is_bluetooth:
            conn_type = ConnectionType.BLUETOOTH
        elif _is_receiver_pid(group.pid):
            conn_type = ConnectionType.WIRELESS_24G
        else:
            conn_type = ConnectionType.WIRED

        slots = _candidate_dev_indices(group)
        found: list[DeviceInfo] = []
        found_slots: set[int] = set()

        if long_node:
            try:
                with HidConnection(long_node) as conn:
                    conn.drain(8)
                    for slot in slots:
                        dev = self._query_hidpp20_slot(conn, slot, group, conn_type)
                        if dev is not None:
                            found.append(dev)
                            found_slots.add(slot)
                            if not _is_receiver_pid(group.pid):
                                break
            except Exception:
                pass

        # Fallback to HID++ 1.0 short report for legacy Unifying or missed slots
        if short_node and (not found or group.pid in UNIFYING_BOLT_PIDS):
            try:
                with HidConnection(short_node) as conn:
                    conn.drain(8)
                    for slot in slots:
                        if slot in found_slots:
                            continue
                        dev = self._query_hidpp10_slot(conn, slot, group, conn_type)
                        if dev is not None:
                            found.append(dev)
                            found_slots.add(slot)
                            if not _is_receiver_pid(group.pid):
                                break
            except Exception:
                pass

        return found
