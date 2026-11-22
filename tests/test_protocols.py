"""Comprehensive protocol packet builder & parser tests."""

from __future__ import annotations

from src.backends.protocols.asus_rog import (
    build_asus_rog_battery_query,
    parse_asus_rog_battery_response,
)
from src.backends.protocols.compx import (
    build_compx_battery_query,
    compute_compx_checksum,
    parse_compx_battery_response,
)
from src.backends.protocols.corsair import (
    build_bragi_read_prop,
    parse_bragi_prop_reply,
    parse_corsair_v2_battery,
    parse_corsair_void_battery,
)
from src.backends.protocols.hyperx import (
    estimate_cloud_flight_percent,
    parse_cloud_2_wireless_charging,
    parse_cloud_2_wireless_level,
    parse_cloud_alpha_reply,
    parse_cloud_flight_battery,
)
from src.backends.protocols.logitech import (
    build_hidpp_long,
    build_hidpp_short,
    parse_battery_status_0x1000,
    parse_battery_voltage_0x1001,
    parse_hidpp10_battery_0x07,
    parse_hidpp10_mileage_0x0d,
    parse_unified_battery_0x1004,
    voltage_mv_to_percent,
)
from src.backends.protocols.mchose import (
    build_mchose_battery_query,
    parse_mchose_battery_response,
)
from src.backends.protocols.razer import (
    build_razer_report,
    compute_razer_crc,
    parse_razer_battery_response,
    parse_razer_charging_response,
)
from src.backends.protocols.sony import (
    parse_dualsense_usb_report,
    parse_pulse_3d_report,
)
from src.backends.protocols.standard_hid import normalize_hid_battery_value
from src.backends.protocols.steelseries import (
    parse_arctis_1_battery,
    parse_arctis_7_battery,
    parse_arctis_7_plus_battery,
    parse_arctis_9_battery,
    parse_arctis_nova_7_battery,
    parse_arctis_nova_pro_battery,
)
from src.models import BatteryStatus


def test_logitech_hidpp20_packets_and_parsers() -> None:
    pkt = build_hidpp_long(1, 0x06, 0x01, [0xAA, 0xBB])
    assert len(pkt) == 20
    assert pkt[0] == 0x11 and pkt[1] == 0x01 and pkt[2] == 0x06 and pkt[3] == 0x1A
    assert pkt[4] == 0xAA and pkt[5] == 0xBB

    # Unified Battery 0x1004
    r_1004 = bytes([0x11, 0x01, 0x06, 0x1A, 17, 2, 0, 0])
    assert parse_unified_battery_0x1004(r_1004) == (17, BatteryStatus.DISCHARGING)
    assert parse_unified_battery_0x1004(bytes([0x11, 0x01, 0x06, 0x1A, 82, 4, 1, 0])) == (
        82,
        BatteryStatus.CHARGING,
    )
    assert parse_unified_battery_0x1004(bytes([0x11, 0x01, 0x06, 0x1A, 100, 8, 3, 0])) == (
        100,
        BatteryStatus.FULL,
    )

    # Battery Status 0x1000
    assert parse_battery_status_0x1000(bytes([0x11, 0x01, 0x05, 0x0A, 65, 50, 0])) == (
        65,
        BatteryStatus.DISCHARGING,
    )

    # Battery Voltage 0x1001 & voltage curve
    assert voltage_mv_to_percent(4200) == 100
    assert voltage_mv_to_percent(3820) == 50
    assert voltage_mv_to_percent(3400) == 0
    mv_bytes = bytes([0x11, 0x01, 0x07, 0x0A, 0x0E, 0xEC, 0x81])  # 3820mV + ext/charging
    parsed_v = parse_battery_voltage_0x1001(mv_bytes)
    assert parsed_v == (50, BatteryStatus.CHARGING, 3820)

    # HID++ 1.0 short reports
    short = build_hidpp_short(2, 0x81, 0x0D)
    assert len(short) == 7 and short[:4] == bytes([0x10, 0x02, 0x81, 0x0D])
    assert parse_hidpp10_battery_0x07(bytes([0x10, 0x02, 0x81, 0x07, 5, 0, 0x21])) == (
        60,
        BatteryStatus.CHARGING,
    )
    assert parse_hidpp10_mileage_0x0d(bytes([0x10, 0x02, 0x81, 0x0D, 88, 0, 0])) == (
        88,
        BatteryStatus.DISCHARGING,
    )


def test_razer_90_byte_protocol() -> None:
    pkt = build_razer_report(0x1F, 0x07, 0x80, 0x02)
    assert len(pkt) == 90
    assert pkt[1] == 0x1F and pkt[5] == 0x02 and pkt[6] == 0x07 and pkt[7] == 0x80
    assert pkt[88] == compute_razer_crc(pkt)

    resp = bytearray(91)
    resp[0] = 0x00  # Windows leading report ID
    resp[1] = 0x02  # status = success
    resp[7] = 0x07
    resp[8] = 0x80
    resp[10] = 128  # ~50% (raw 0..255 at payload offset 9)
    assert parse_razer_battery_response(bytes(resp)) == 50

    chg = bytearray(90)
    chg[0] = 0x02
    chg[6] = 0x07
    chg[7] = 0x84
    chg[9] = 0x01
    assert parse_razer_charging_response(bytes(chg)) is True


def test_mchose_v9_pro_protocol() -> None:
    req = build_mchose_battery_query()
    assert len(req) == 64
    assert req[:3] == bytes([0x55, 0x65, 0x01])
    resp = bytes([0x55, 0x65, 20, 0x02]) + bytes(60)
    assert parse_mchose_battery_response(resp) == 20
    assert parse_mchose_battery_response(bytes([0x55, 0x65, 0x00, 0x01])) is None


def test_compx_17_byte_protocol() -> None:
    req = build_compx_battery_query(17)
    assert len(req) == 17
    assert req[0] == 0x08 and req[1] == 0x04
    assert req[16] == compute_compx_checksum(req)
    assert (sum(req[:17]) & 0xFF) == 0x55

    # Online 75%, charging=1, voltage=4010mV (0x0FAA)
    resp = bytes([0x08, 0x04, 0, 0, 0, 0x02, 75, 1, 0x0F, 0xAA]) + bytes(7)
    assert parse_compx_battery_response(resp) == (75, BatteryStatus.CHARGING, 4010)
    # Offline mouse (byte 5 == 0x00)
    offline = bytes([0x08, 0x04, 0, 0, 0, 0x00, 0, 0, 0, 0]) + bytes(7)
    assert parse_compx_battery_response(offline) is None


def test_steelseries_protocols() -> None:
    assert parse_arctis_7_battery(bytes([0x06, 0x18, 72])) == (72, BatteryStatus.DISCHARGING)
    assert parse_arctis_1_battery(bytes([0x06, 0x12, 0x00, 85])) == (85, BatteryStatus.DISCHARGING)
    assert parse_arctis_1_battery(bytes([0x06, 0x12, 0x01, 0])) is None
    assert parse_arctis_9_battery(bytes([0x00, 0x20, 0x00, 0x7F, 0x01])) == (50, BatteryStatus.CHARGING)
    assert parse_arctis_7_plus_battery(bytes([0x00, 0x03, 3, 0x00])) == (75, BatteryStatus.DISCHARGING)
    assert parse_arctis_nova_7_battery(bytes([0x00, 0xB0, 2, 0x03]), discrete=True) == (
        50,
        BatteryStatus.DISCHARGING,
    )
    assert parse_arctis_nova_7_battery(bytes([0x00, 0xB0, 64, 0x01]), discrete=False) == (
        64,
        BatteryStatus.CHARGING,
    )
    nova_pro = bytearray(16)
    nova_pro[6] = 6
    nova_pro[15] = 0x08
    assert parse_arctis_nova_pro_battery(bytes(nova_pro)) == (75, BatteryStatus.DISCHARGING)


def test_corsair_protocols() -> None:
    assert parse_corsair_void_battery(bytes([0x64, 0x00, 0x80 | 68, 0x00, 1])) == (
        68,
        BatteryStatus.DISCHARGING,
    )
    assert parse_corsair_void_battery(bytes([0x64, 0x00, 90, 0x00, 4])) == (
        90,
        BatteryStatus.CHARGING,
    )
    req = build_bragi_read_prop(0x09, 0x0F)
    assert req[:4] == bytes([0x02, 0x09, 0x02, 0x0F])
    reply = bytes([0x01, 0x01, 0x02, 0x00]) + (845).to_bytes(4, "little")
    assert parse_bragi_prop_reply(reply) == 845
    assert parse_corsair_v2_battery(bytes([0, 0, 0, 0, 0x20, 0x03])) == 80  # 800 -> 80%


def test_hyperx_asus_sony_and_standard_hid() -> None:
    assert estimate_cloud_flight_percent(4120) == 100
    assert parse_cloud_flight_battery(bytes([0x21, 0xFF, 0x05, 0x10, 0x20])) == (
        100,
        BatteryStatus.CHARGING,
        0x1020,
    )
    assert parse_cloud_2_wireless_level(bytes([0x06, 0xFF, 0xBB, 0x02, 0, 0x0F, 0xA0, 62])) == (
        62,
        4000,
    )
    assert parse_cloud_2_wireless_charging(bytes([0x06, 0xFF, 0xBB, 0x03, 1])) is True
    assert parse_cloud_alpha_reply(bytes([0x21, 0xBB, 0x0B, 93]), 0x0B) == 93

    rog_req = build_asus_rog_battery_query(65)
    assert rog_req[:3] == bytes([0x00, 0x12, 0x07])
    assert parse_asus_rog_battery_response(bytes([0x00, 0x12, 0x07, 0x00, 0x01, 77])) == (
        77,
        BatteryStatus.CHARGING,
    )

    assert parse_pulse_3d_report(bytes([0xB0, 0, 0, 70, 0x08, 0, 0, 0])) == (
        70,
        BatteryStatus.DISCHARGING,
    )
    ds = bytearray(64)
    ds[0] = 0x01
    ds[53] = 0x16  # charging, level 6 (~65%)
    assert parse_dualsense_usb_report(bytes(ds)) == (65, BatteryStatus.CHARGING)

    assert normalize_hid_battery_value(128, 0, 255) == 50
    assert normalize_hid_battery_value(3, 0, 4) == 75
    assert normalize_hid_battery_value(85, 0, 100) == 85
