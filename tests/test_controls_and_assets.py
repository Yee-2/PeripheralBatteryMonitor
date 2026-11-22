"""Tests for hardware parameter builders/parsers, brand PNG assets, per-device alerts, and read-only live controls."""

from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtWidgets import QApplication

from src.config import AppConfig
from src.controls.controller import DeviceControlService
from src.controls.hid_controls import (
    build_hyperx_alpha_inactive,
    build_hyperx_alpha_sidetone,
    build_hyperx_alpha_voice_prompt,
    build_logi_set_dpi,
    build_logi_set_report_rate,
    build_mchose_get_eq,
    build_mchose_set_eq,
    build_razer_set_brightness,
    build_razer_set_dpi,
    build_razer_set_idle_time,
    build_razer_set_polling_rate,
    build_steelseries_inactive_time,
    build_steelseries_sidetone,
    parse_logi_current_dpi,
    parse_logi_dpi_list,
    parse_logi_report_rate_mask,
    parse_mchose_eq_response,
)
from src.core.monitor import DeviceMonitorWorker, DeviceStateManager
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo
from src.ui.brand_assets import (
    brand_to_slug,
    generate_all_brand_logos,
    get_brand_logo_pixmap,
    get_device_visual_pixmap,
)


def test_logitech_and_mchose_control_packets() -> None:
    dpi_list_resp = bytes(
        [0x11, 0x01, 0x0A, 0x1A, 0x00, 0x00, 0x64, 0xE0, 0x32, 0x64, 0x00, 0x00, 0x00]
    )
    assert parse_logi_dpi_list(dpi_list_resp) == (100, 25600, 50)

    cur_dpi_resp = bytes([0x11, 0x01, 0x0A, 0x2A, 0x00, 0x0A, 0x28, 0x03, 0x20, 0x00])
    assert parse_logi_current_dpi(cur_dpi_resp) == 2600

    set_dpi_pkt = build_logi_set_dpi(1, 10, 1600)
    assert len(set_dpi_pkt) == 20
    assert set_dpi_pkt[2] == 10 and (set_dpi_pkt[3] >> 4) == 3
    assert ((set_dpi_pkt[5] << 8) | set_dpi_pkt[6]) == 1600

    assert parse_logi_report_rate_mask(0x8B) == [1000, 500, 250, 125]
    rr_pkt = build_logi_set_report_rate(1, 9, 500)
    assert rr_pkt[2] == 9 and (rr_pkt[3] >> 4) == 2 and rr_pkt[4] == 2

    eq_get = build_mchose_get_eq()
    assert len(eq_get) == 64 and eq_get[:2] == bytes([0x55, 0x11])
    assert parse_mchose_eq_response(bytes([0x55, 0x11, 2, 0])) == 2
    assert parse_mchose_eq_response(bytes([0x55, 0x11, 9, 0])) is None
    eq_set = build_mchose_set_eq(1)
    assert eq_set[:4] == bytes([0x55, 0x21, 0x01, 1])


def test_razer_steelseries_hyperx_control_builders() -> None:
    r_dpi = build_razer_set_dpi(0x1F, 1600)
    assert len(r_dpi) == 90 and r_dpi[6] == 0x04 and r_dpi[7] == 0x05
    assert ((r_dpi[9] << 8) | r_dpi[10]) == 1600

    r_hz = build_razer_set_polling_rate(0x1F, 500)
    assert r_hz[6] == 0x00 and r_hz[7] == 0x05 and r_hz[8] == 0x02

    r_br = build_razer_set_brightness(0x1F, 100)
    assert r_br[6] == 0x0F and r_br[7] == 0x04 and r_br[10] == 255

    r_idle = build_razer_set_idle_time(0x1F, 5)
    assert r_idle[6] == 0x07 and r_idle[7] == 0x03 and ((r_idle[8] << 8) | r_idle[9]) == 300

    assert build_steelseries_sidetone(100, is_nova=True) == bytes([0x00, 0x39, 3])
    assert build_steelseries_inactive_time(20, is_nova=True) == bytes([0x00, 0xA3, 20])
    assert build_hyperx_alpha_sidetone(True)[:4] == bytes([0x21, 0xBB, 0x10, 0x01])
    assert build_hyperx_alpha_inactive(30)[:4] == bytes([0x21, 0xBB, 0x12, 30])
    assert build_hyperx_alpha_voice_prompt(False)[:4] == bytes([0x21, 0xBB, 0x13, 0x00])


def test_brand_assets_generation_and_loading(tmp_path: Path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    _app = QApplication.instance() or QApplication([])

    assert brand_to_slug("Logitech") == "logitech"
    assert brand_to_slug("MCHOSE") == "mchose"
    assert brand_to_slug("ASUS ROG") == "asus_rog"
    assert brand_to_slug("SomeRandomBrand") == "generic"

    generated = generate_all_brand_logos(tmp_path, size=64)
    assert len(generated) >= 25
    assert (tmp_path / "logitech.png").exists()
    assert (tmp_path / "mchose.png").exists()

    pm = get_brand_logo_pixmap("Logitech", size=32)
    assert not pm.isNull() and pm.width() == 32

    dev = DeviceInfo(
        device_id="usb:test",
        name="PRO X Wireless",
        brand="Logitech",
        category=DeviceCategory.MOUSE,
        connection=ConnectionType.WIRELESS_24G,
        battery_percent=50,
        status=BatteryStatus.DISCHARGING,
    )
    vis = get_device_visual_pixmap(dev, size=48)
    assert not vis.isNull() and vis.width() == 48 and vis.height() == 48


def test_per_device_low_battery_threshold_override() -> None:
    mgr = DeviceStateManager()
    mouse = DeviceInfo(
        device_id="usb:mouse1",
        name="Mouse",
        brand="Logitech",
        category=DeviceCategory.MOUSE,
        connection=ConnectionType.WIRELESS_24G,
        battery_percent=28,
        status=BatteryStatus.DISCHARGING,
    )
    # Global threshold 20% would NOT trigger, but per-device threshold 30% DOES trigger
    alerts_global = mgr.check_low_battery_alerts(
        [mouse], enabled=True, threshold=20, per_device_thresholds={}, now_monotonic=100.0
    )
    assert len(alerts_global) == 0

    alerts_override = mgr.check_low_battery_alerts(
        [mouse],
        enabled=True,
        threshold=20,
        per_device_thresholds={"usb:mouse1": 30},
        now_monotonic=120.0,
    )
    assert len(alerts_override) == 1


def test_live_readonly_device_controls() -> None:
    worker = DeviceMonitorWorker(AppConfig())
    devices = worker.scan_once_sync()
    svc = DeviceControlService()
    for dev in devices:
        params = svc.read_device_params(dev)
        assert isinstance(params, list)
        assert len(params) > 0
