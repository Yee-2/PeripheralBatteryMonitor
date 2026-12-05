"""Tests for v3.0 features: wheel-safe widgets, flicker-free diffing, staged draft/save, vendor packets, and desktop pet."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPoint, QPointF, QRect, QSize, Qt
from PyQt6.QtGui import QEnterEvent, QWheelEvent
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton

from src.config import AppConfig, clone_config, load_config, save_config
from src.controls.hid_controls import (
    build_asus_rog_commit,
    build_asus_rog_set_brightness,
    build_asus_rog_set_dpi,
    build_asus_rog_set_lod,
    build_asus_rog_set_polling_rate,
    build_asus_rog_set_sleep_time,
    build_bragi_set_prop,
    build_compx_read_reg,
    build_compx_set_angle_snap,
    build_compx_set_debounce,
    build_compx_set_dpi,
    build_compx_set_lod,
    build_compx_set_motion_sync,
    build_compx_set_polling_rate,
    build_compx_set_sleep_time,
    build_hyperx_alpha_mic_mute,
    build_logi_set_backlight,
    build_logi_set_current_profile,
    build_logi_set_extended_report_rate,
    build_logi_set_fn_inversion,
    build_logi_set_hires_wheel_mode,
    build_logi_set_onboard_mode,
    build_logi_set_rgb_effect,
    build_logi_set_sidetone,
    build_logi_set_smartshift,
    build_mchose_get_sidetone,
    build_mchose_set_sidetone,
    build_mchose_set_sleep_time,
    build_mchose_set_surround,
    build_razer_get_dpi,
    build_razer_set_led_effect,
    build_razer_set_low_battery_threshold,
    build_steelseries_bt_auto_enable,
    build_steelseries_bt_call_atten,
    build_steelseries_mic_led,
    build_steelseries_mouse_dpi,
    build_steelseries_mouse_polling,
    build_steelseries_volume_limiter,
    build_void_sidetone,
    build_void_voice_prompt,
    parse_compx_dpi_response,
    parse_compx_polling_response,
    parse_logi_backlight_status,
    parse_logi_current_profile,
    parse_logi_extended_current_rate,
    parse_logi_extended_report_rates,
    parse_logi_fn_inversion,
    parse_logi_hires_wheel_mode,
    parse_logi_onboard_desc,
    parse_logi_onboard_mode,
    parse_logi_smartshift_status,
    parse_mchose_sidetone_response,
    parse_mchose_sleep_response,
    parse_mchose_surround_response,
    parse_razer_brightness_response,
    parse_razer_dpi_response,
    parse_razer_idle_response,
    parse_razer_low_battery_response,
    parse_razer_polling_response,
)
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo
from src.ui.control_panel import DeviceControlPanel
from src.ui.floating_pet import (
    FloatingPetWidget,
    clamp_rect_to_screen,
    compute_edge_snap_target,
    compute_popup_position,
    select_available_geometry_for_rect,
)
from src.ui.icons import render_ui_icon, render_ui_pixmap
from src.ui.main_window import MainWindow
from src.ui.pet_renderer import PetMood, PetRenderState
from src.ui.settings_dialog import SettingsDialog
from src.ui.theme import get_palette, get_stylesheet
from src.ui.widgets_animated import (
    AnimatedProgressBar,
    CircularBatteryGauge,
    NoWheelComboBox,
    NoWheelSlider,
    NoWheelSpinBox,
)


_APP: QApplication | None = None


def _ensure_qapp() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def _make_wheel_event() -> QWheelEvent:
    return QWheelEvent(
        QPointF(10, 10),
        QPointF(10, 10),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )


def test_no_wheel_controls_ignore_unfocused_wheel() -> None:
    _ensure_qapp()

    slider = NoWheelSlider(Qt.Orientation.Horizontal)
    slider.setRange(0, 100)
    slider.setValue(50)
    ev1 = _make_wheel_event()
    ev1.setAccepted(True)
    slider.wheelEvent(ev1)
    assert not ev1.isAccepted()
    assert slider.value() == 50

    spin = NoWheelSpinBox()
    spin.setRange(0, 100)
    spin.setSingleStep(5)
    spin.setSuffix("%")
    spin.setSpecialValueText("跟随全局 (20%)")
    spin.setValue(25)
    assert spin._val_lbl.text() == "25%"
    ev2 = _make_wheel_event()
    ev2.setAccepted(True)
    spin.wheelEvent(ev2)
    assert not ev2.isAccepted()
    assert spin.value() == 25

    # Test modern stepper +/- buttons and specialValueText
    spin._inc_btn.click()
    assert spin.value() == 30 and spin._val_lbl.text() == "30%"
    spin.setValue(0)
    assert spin._val_lbl.text() == "跟随全局 (20%)"
    assert not spin._dec_btn.isEnabled()
    assert spin._inc_btn.isEnabled()

    combo = NoWheelComboBox()
    combo.addItems(["A", "B", "C"])
    combo.setCurrentIndex(1)
    ev3 = _make_wheel_event()
    ev3.setAccepted(True)
    combo.wheelEvent(ev3)
    assert not ev3.isAccepted()
    assert combo.currentIndex() == 1


def test_progress_bar_and_card_diff_no_flicker() -> None:
    _ensure_qapp()

    bar = AnimatedProgressBar()
    bar.set_state(75, BatteryStatus.DISCHARGING, animate=True)
    assert bar._display_val == 75.0
    assert bar._anim.state() == bar._anim.State.Stopped

    # Same percentage refresh must never restart animation
    bar.set_state(75, BatteryStatus.DISCHARGING, animate=True)
    assert bar._anim.state() == bar._anim.State.Stopped
    assert bar._display_val == 75.0

    # Real percentage change animates smoothly
    bar.set_state(70, BatteryStatus.DISCHARGING, animate=True)
    assert bar._target_val == 70.0
    assert bar._anim.state() == bar._anim.State.Running
    bar._anim.stop()

    gauge = CircularBatteryGauge()
    gauge.set_state(80, BatteryStatus.DISCHARGING)
    assert gauge._display_val == 80.0
    assert gauge._anim.state() == gauge._anim.State.Stopped
    gauge.set_state(80, BatteryStatus.DISCHARGING)
    assert gauge._anim.state() == gauge._anim.State.Stopped

    cfg = AppConfig(floating_pet_enabled=False)
    win = MainWindow(cfg)
    d1 = DeviceInfo(
        device_id="usb:dev1",
        name="PRO X Wireless",
        brand="Logitech",
        category=DeviceCategory.MOUSE,
        connection=ConnectionType.WIRELESS_24G,
        battery_percent=80,
        status=BatteryStatus.DISCHARGING,
    )
    d2 = DeviceInfo(
        device_id="usb:dev2",
        name="Jet75-II",
        brand="MCHOSE",
        category=DeviceCategory.KEYBOARD,
        connection=ConnectionType.WIRED,
        battery_percent=None,
        status=BatteryStatus.WIRED_POWER,
    )
    win.update_devices([d1, d2], datetime.now())
    first_card_id = id(win._cards["usb:dev1"])

    # Refresh with updated battery on d1: card instance must be reused in place
    d1_next = DeviceInfo(
        device_id="usb:dev1",
        name="PRO X Wireless",
        brand="Logitech",
        category=DeviceCategory.MOUSE,
        connection=ConnectionType.WIRELESS_24G,
        battery_percent=79,
        status=BatteryStatus.DISCHARGING,
    )
    win.update_devices([d1_next, d2], datetime.now())
    assert id(win._cards["usb:dev1"]) == first_card_id
    assert win._cards["usb:dev1"]._pct_lbl.text() == "79%"
    win.close()


def test_control_panel_staged_draft_and_batch_save() -> None:
    _ensure_qapp()

    cfg = AppConfig()
    panel = DeviceControlPanel(cfg)

    dev = DeviceInfo(
        device_id="usb:mouse_test",
        name="PRO X Wireless",
        brand="Logitech",
        category=DeviceCategory.MOUSE,
        connection=ConnectionType.WIRELESS_24G,
        battery_percent=60,
        status=BatteryStatus.DISCHARGING,
    )

    immediate_calls: list[tuple] = []
    save_calls: list[tuple] = []
    panel.param_apply_requested.connect(lambda d, k, v: immediate_calls.append((d.device_id, k, v)))
    panel.params_save_requested.connect(lambda d, chg: save_calls.append((d.device_id, dict(chg))))

    panel.set_device(dev, force_reload=True)
    params = [
        DeviceParam(
            key="logi_dpi",
            label="鼠标硬件 DPI",
            section="硬件参数 (Logitech HID++)",
            param_type=ParamType.SLIDER,
            value=800,
            min_val=400,
            max_val=3200,
            step=100,
            unit=" DPI",
            presets=[("800", 800), ("1600", 1600)],
        ),
        DeviceParam(
            key="logi_report_rate",
            label="无线轮询回报率",
            section="硬件参数 (Logitech HID++)",
            param_type=ParamType.CHOICE,
            value=1000,
            choices=[("500 Hz", 500), ("1000 Hz", 1000)],
        ),
        DeviceParam(
            key="win_mouse_accel",
            label="鼠标加速",
            section="Windows 系统调节",
            param_type=ParamType.TOGGLE,
            value=False,
        ),
    ]
    panel.set_params(dev.device_id, params)

    assert not panel.has_unsaved_changes()
    assert not panel._save_btn.isEnabled()

    # Click preset chip "1600" & toggle switch -> must ONLY stage draft, never emit apply
    chip_1600 = next(
        b for b in panel._body.findChildren(QPushButton) if b.property("presetChip") and b.text() == "1600"
    )
    chip_1600.click()
    btn_500 = next(
        b for b in panel._body.findChildren(QPushButton) if b.property("segmented") and b.text() == "500 Hz"
    )
    btn_500.click()

    assert immediate_calls == []
    assert save_calls == []
    assert panel.dirty_changes() == {"logi_dpi": 1600, "logi_report_rate": 500}
    assert panel._save_btn.isEnabled()
    assert panel._discard_btn.isEnabled()

    # Background poll update for same device must NOT wipe unsaved draft
    dev_refreshed = DeviceInfo(
        device_id="usb:mouse_test",
        name="PRO X Wireless",
        brand="Logitech",
        category=DeviceCategory.MOUSE,
        connection=ConnectionType.WIRELESS_24G,
        battery_percent=59,
        status=BatteryStatus.DISCHARGING,
    )
    panel.set_device(dev_refreshed, force_reload=False)
    assert panel.dirty_changes() == {"logi_dpi": 1600, "logi_report_rate": 500}

    # Discard reverts all controls and clears dirty changes
    panel.discard_changes()
    assert panel.dirty_changes() == {}
    assert not panel._save_btn.isEnabled()

    # Stage again and click Save
    chip_1600.click()
    btn_500.click()
    panel._save_btn.click()
    assert len(save_calls) == 1
    assert save_calls[0][1] == {"logi_dpi": 1600, "logi_report_rate": 500}

    # Partial failure: dpi succeeds, report rate fails -> report rate remains dirty
    panel.on_batch_applied(
        dev.device_id,
        [
            ControlResult(True, "logi_dpi", 1600, "ok"),
            ControlResult(False, "logi_report_rate", 500, "timeout"),
        ],
    )
    assert panel.dirty_changes() == {"logi_report_rate": 500}


def test_extended_vendor_packet_builders_and_parsers() -> None:
    # Logitech extended features
    assert parse_logi_extended_report_rates(0x7F) == [125, 250, 500, 1000, 2000, 4000, 8000]
    assert parse_logi_extended_current_rate(bytes([0x11, 1, 9, 0x1A, 5])) == 4000
    assert build_logi_set_extended_report_rate(1, 9, 8000)[4] == 6

    assert parse_logi_smartshift_status(bytes([0x11, 1, 5, 0x0A, 1, 40])) == (1, 40)
    ss_pkt = build_logi_set_smartshift(1, 5, 2, 60)
    assert ss_pkt[4] == 2 and ss_pkt[5] == 60

    assert parse_logi_hires_wheel_mode(bytes([0x11, 1, 6, 0x1A, 0x06])) == (True, True)
    hr_pkt = build_logi_set_hires_wheel_mode(1, 6, True, False)
    assert hr_pkt[4] == 0x02

    assert parse_logi_onboard_desc(bytes([0x11, 1, 7, 0x0A, 1, 4, 1, 5])) == 5
    assert parse_logi_onboard_mode(bytes([0x11, 1, 7, 0x2A, 1])) == 1
    assert parse_logi_current_profile(bytes([0x11, 1, 7, 0x4A, 0x00, 0x02])) == 2
    assert build_logi_set_onboard_mode(1, 7, 2)[4] == 2
    assert build_logi_set_current_profile(1, 7, 3)[5] == 3

    assert parse_logi_fn_inversion(bytes([0x11, 1, 8, 0x0A, 1])) is True
    assert build_logi_set_fn_inversion(1, 8, True)[5] == 1
    assert parse_logi_backlight_status(bytes([0x11, 1, 9, 0x0A, 1, 0, 80])) == (True, 80)
    assert build_logi_set_backlight(1, 9, True, 60)[4:7] == bytes([1, 0, 60])
    assert build_logi_set_sidetone(1, 10, 75)[4] == 75
    assert build_logi_set_rgb_effect(1, 11, 3)[5] == 3

    # Razer extended packets
    assert build_razer_get_dpi(0x1F)[6:8] == bytes([0x04, 0x85])
    r_dpi = bytearray(90)
    r_dpi[0], r_dpi[6], r_dpi[7], r_dpi[9], r_dpi[10] = 0x02, 0x04, 0x85, 0x0C, 0x80
    assert parse_razer_dpi_response(bytes(r_dpi)) == 3200
    r_hz = bytearray(90)
    r_hz[0], r_hz[6], r_hz[7], r_hz[8] = 0x02, 0x00, 0x85, 0x20
    assert parse_razer_polling_response(bytes(r_hz)) == 4000
    r_br = bytearray(90)
    r_br[0], r_br[6], r_br[7], r_br[10] = 0x02, 0x0F, 0x84, 255
    assert parse_razer_brightness_response(bytes(r_br)) == 100
    r_id = bytearray(90)
    r_id[0], r_id[6], r_id[7], r_id[8], r_id[9] = 0x02, 0x07, 0x83, 0x01, 0x2C
    assert parse_razer_idle_response(bytes(r_id)) == 5
    r_low = bytearray(90)
    r_low[0], r_low[6], r_low[7], r_low[8] = 0x02, 0x07, 0x81, 51
    assert parse_razer_low_battery_response(bytes(r_low)) == 20
    assert build_razer_set_led_effect(0x1F, 3)[6:8] == bytes([0x0F, 0x02])
    assert build_razer_set_low_battery_threshold(0x1F, 20)[6:8] == bytes([0x07, 0x01])

    # MCHOSE extended headset
    assert build_mchose_get_sidetone()[:2] == bytes([0x55, 0x12])
    assert parse_mchose_sidetone_response(bytes([0x55, 0x12, 1])) is True
    assert build_mchose_set_sidetone(True)[:4] == bytes([0x55, 0x22, 0x01, 1])
    assert parse_mchose_surround_response(bytes([0x55, 0x13, 1])) is True
    assert build_mchose_set_surround(False)[:4] == bytes([0x55, 0x23, 0x01, 0])
    assert parse_mchose_sleep_response(bytes([0x55, 0x15, 15])) == 15
    assert build_mchose_set_sleep_time(15)[:4] == bytes([0x55, 0x25, 0x01, 15])

    # CompX mouse packets + checksum
    for pkt in (
        build_compx_read_reg(0x04, 2),
        build_compx_set_dpi(3200),
        build_compx_set_polling_rate(4000),
        build_compx_set_sleep_time(5),
        build_compx_set_debounce(4),
        build_compx_set_lod(2),
        build_compx_set_motion_sync(True),
        build_compx_set_angle_snap(False),
    ):
        assert len(pkt) == 17
        assert (sum(pkt[:17]) & 0xFF) == 0x55
    assert parse_compx_dpi_response(bytes([0x08, 0x08, 0, 0, 0x04, 2, 0x00, 64]) + bytes(9)) == 3200
    assert parse_compx_polling_response(bytes([0x08, 0x08, 0, 0, 0x00, 1, 0x20]) + bytes(10)) == 4000

    # SteelSeries, HyperX, Corsair, ASUS ROG
    assert build_steelseries_mic_led(3) == bytes([0x00, 0xAE, 3])
    assert build_steelseries_volume_limiter(True) == bytes([0x00, 0x3A, 1])
    assert build_steelseries_bt_auto_enable(True) == bytes([0x00, 0xB2, 1])
    assert build_steelseries_bt_call_atten(2) == bytes([0x00, 0xB3, 2])
    assert build_steelseries_mouse_dpi(1600) == bytes([0x0B, 0x00, 0x01, 16])
    assert build_steelseries_mouse_polling(500) == bytes([0x04, 0x00, 2])

    assert build_hyperx_alpha_mic_mute(True)[:4] == bytes([0x21, 0xBB, 0x14, 1])
    assert build_bragi_set_prop(0x09, 0x3E, 500)[:4] == bytes([0x02, 0x09, 0x01, 0x3E])
    assert build_void_sidetone(50)[0] == 0xFF
    assert build_void_voice_prompt(False) == bytes([0xC9, 0x67, 0])

    assert build_asus_rog_set_dpi(1600)[:3] == bytes([0x00, 0x51, 0x31])
    assert build_asus_rog_set_polling_rate(1000)[5] == 0x03
    assert build_asus_rog_set_sleep_time(5)[5] == 0x03
    assert build_asus_rog_set_lod(2)[5] == 0x01
    assert build_asus_rog_set_brightness(100)[5] == 4
    assert build_asus_rog_commit()[:3] == bytes([0x00, 0x50, 0x55])


def test_disabled_pet_stays_hidden_after_device_updates() -> None:
    app = _ensure_qapp()
    pet = FloatingPetWidget(AppConfig(floating_pet_enabled=False))
    pet.update_devices(
        [
            DeviceInfo(
                device_id="wireless:mouse",
                name="Wireless Mouse",
                brand="Generic",
                category=DeviceCategory.MOUSE,
                connection=ConnectionType.WIRELESS_24G,
                battery_percent=72,
                status=BatteryStatus.DISCHARGING,
            )
        ]
    )
    app.processEvents()

    assert not pet.isVisible()
    assert not pet._popup.isVisible()
    assert not pet._anim_timer.isActive()
    pet.close()


def test_disabled_pet_config_refresh_keeps_popup_rows_cleared() -> None:
    _ensure_qapp()
    pet = FloatingPetWidget(AppConfig(floating_pet_enabled=False))
    pet.update_devices(
        [
            DeviceInfo(
                device_id="wireless:mouse",
                name="Wireless Mouse",
                brand="Generic",
                category=DeviceCategory.MOUSE,
                connection=ConnectionType.WIRELESS_24G,
                battery_percent=72,
                status=BatteryStatus.DISCHARGING,
            )
        ]
    )

    pet.update_config(AppConfig(floating_pet_enabled=False, theme="light"))

    assert pet._popup.row_count() == 0
    assert pet._popup._empty_lbl is None
    assert not pet._popup.isVisible()
    pet.close()


def test_legacy_sidebar_setting_is_ignored(tmp_path: Path) -> None:
    cfg_path = tmp_path / "legacy-config.json"
    cfg_path.write_text(
        json.dumps(
            {
                "floating_pet_enabled": False,
                "floating_sidebar_enabled": True,
            }
        ),
        encoding="utf-8",
    )

    cfg = load_config(cfg_path)

    assert cfg.floating_pet_enabled is False
    assert getattr(cfg, "floating_sidebar_enabled", False) is False


def test_pet_animation_is_idle_when_auto_peek_is_disabled() -> None:
    app = _ensure_qapp()
    pet = FloatingPetWidget(
        AppConfig(floating_pet_enabled=True, floating_pet_auto_peek=False)
    )
    pet.show()
    app.processEvents()
    active = pet._anim_timer.isActive()
    pet.close()

    assert not active


def test_auto_peek_timer_starts_when_enabled_at_runtime() -> None:
    app = _ensure_qapp()
    pet = FloatingPetWidget(
        AppConfig(floating_pet_enabled=True, floating_pet_auto_peek=False)
    )
    pet.show()
    app.processEvents()
    cfg = clone_config(pet._config)
    cfg.floating_pet_auto_peek = True
    pet.update_config(cfg)
    timer_active = pet._peek_timer.isActive()
    pet.close()

    assert timer_active


def test_auto_peek_restarts_after_popup_closes_after_timeout() -> None:
    app = _ensure_qapp()
    pet = FloatingPetWidget(
        AppConfig(
            floating_pet_enabled=True,
            floating_pet_auto_peek=True,
            floating_pet_mode="edge_dock",
        )
    )
    pet.show()
    app.processEvents()
    pet._show_popup()
    app.processEvents()
    assert pet._popup.isVisible()

    # Simulate the one-shot timer expiring while the device popup is still open.
    pet._peek_timer.stop()
    pet._enter_peek()
    assert not pet._compact_mode

    pet._maybe_hide_popup()
    app.processEvents()

    assert not pet._popup.isVisible()
    assert pet._peek_timer.isActive()
    pet.close()


def test_switching_to_fixed_mode_exits_peek() -> None:
    app = _ensure_qapp()
    pet = FloatingPetWidget(
        AppConfig(
            floating_pet_enabled=True,
            floating_pet_auto_peek=True,
            floating_pet_mode="edge_dock",
        )
    )
    pet.show()
    app.processEvents()
    pet._peek_timer.stop()
    pet._set_compact_mode(True, animate=False)
    cfg = clone_config(pet._config)
    cfg.floating_pet_mode = "fixed"
    pet.update_config(cfg)
    still_peeking = pet._compact_mode
    pet.close()

    assert not still_peeking


def test_hidden_pet_stops_animation_and_related_timers() -> None:
    app = _ensure_qapp()
    pet = FloatingPetWidget(AppConfig(floating_pet_enabled=True))
    pet.update_devices(
        [
            DeviceInfo(
                device_id="wireless:headset",
                name="Wireless Headset",
                brand="Generic",
                category=DeviceCategory.HEADSET,
                connection=ConnectionType.BLUETOOTH,
                battery_percent=68,
                status=BatteryStatus.CHARGING,
            )
        ]
    )
    pet.show()
    app.processEvents()
    pet._show_popup()
    app.processEvents()
    row = pet._popup._rows["wireless:headset"]
    assert row._bar._shimmer_timer.isActive()

    for timer in (
        pet._anim_timer,
        pet._click_timer,
        pet._hover_close_timer,
        pet._peek_timer,
        pet._blink_timer,
        pet._blink_close_timer,
    ):
        timer.start(1000)
    pet.set_enabled(False)
    all_stopped = all(
        not timer.isActive()
        for timer in (
            pet._anim_timer,
            pet._click_timer,
            pet._hover_close_timer,
            pet._peek_timer,
            pet._blink_timer,
            pet._blink_close_timer,
        )
    )
    shimmer_stopped = not row._bar._shimmer_timer.isActive()
    popup_hidden = not pet._popup.isVisible()
    pet.close()

    assert all_stopped
    assert shimmer_stopped
    assert popup_hidden


def test_single_click_bounces_without_opening_popup() -> None:
    app = _ensure_qapp()
    from PyQt6.QtTest import QTest

    pet = FloatingPetWidget(AppConfig(floating_pet_enabled=True))
    pet.show()
    app.processEvents()
    pet._click_timer.setInterval(40)

    QTest.mouseClick(pet, Qt.MouseButton.LeftButton, pos=pet.rect().center())
    QTest.qWait(70)
    app.processEvents()

    assert pet._bounce_ticks > 0
    assert not pet._popup.isVisible()
    pet.close()


def test_double_click_opens_popup_without_single_click_action() -> None:
    app = _ensure_qapp()
    from PyQt6.QtTest import QTest

    pet = FloatingPetWidget(AppConfig(floating_pet_enabled=True))
    pet.show()
    app.processEvents()
    pet._click_timer.setInterval(160)

    QTest.mouseClick(pet, Qt.MouseButton.LeftButton, pos=pet.rect().center())
    QTest.mouseDClick(pet, Qt.MouseButton.LeftButton, pos=pet.rect().center())
    QTest.qWait(200)
    app.processEvents()

    assert pet._popup.isVisible()
    assert pet._bounce_ticks == 0
    pet.close()


def test_current_mood_handles_offline_devices() -> None:
    _ensure_qapp()
    pet = FloatingPetWidget(AppConfig(floating_pet_enabled=True))
    pet.update_devices(
        [
            DeviceInfo(
                device_id="bt:offline",
                name="Offline Mouse",
                brand="Generic",
                category=DeviceCategory.MOUSE,
                connection=ConnectionType.BLUETOOTH,
                battery_percent=None,
                status=BatteryStatus.UNKNOWN,
                is_online=False,
            )
        ]
    )

    assert pet.current_mood() == PetMood.OFFLINE
    pet.close()


def test_current_mood_handles_cached_sleeping_devices() -> None:
    _ensure_qapp()
    pet = FloatingPetWidget(AppConfig(floating_pet_enabled=True))
    pet.update_devices(
        [
            DeviceInfo(
                device_id="2g:sleeping",
                name="Sleeping Headset",
                brand="Generic",
                category=DeviceCategory.HEADSET,
                connection=ConnectionType.WIRELESS_24G,
                battery_percent=61,
                status=BatteryStatus.SLEEPING,
                is_online=False,
            )
        ]
    )

    assert pet.current_mood() == PetMood.SLEEPING
    assert pet._build_render_state().summary_text == "休眠"
    pet.close()


def test_offline_pet_summary_does_not_show_stale_battery() -> None:
    _ensure_qapp()
    pet = FloatingPetWidget(AppConfig(floating_pet_enabled=True))
    pet.update_devices(
        [
            DeviceInfo(
                device_id="bt:offline-battery",
                name="Disconnected Mouse",
                brand="Generic",
                category=DeviceCategory.MOUSE,
                connection=ConnectionType.BLUETOOTH,
                battery_percent=74,
                status=BatteryStatus.DISCHARGING,
                is_online=False,
            )
        ]
    )

    state = pet._build_render_state()
    assert state.mood == PetMood.OFFLINE
    assert state.lowest_percent is None
    assert state.summary_text == "离线"
    pet.close()


def test_render_state_clamps_gaze_offset() -> None:
    state = PetRenderState(
        mood=PetMood.CALM,
        lowest_percent=55,
        charging_count=0,
        online_count=1,
        gaze_x=2.5,
        gaze_y=-3.0,
    )

    assert state.gaze_x == 1.0
    assert state.gaze_y == -1.0


def test_active_animation_starts_for_hover_or_bounce() -> None:
    app = _ensure_qapp()
    pet = FloatingPetWidget(AppConfig(floating_pet_enabled=True))
    pet.show()
    app.processEvents()
    assert not pet._anim_timer.isActive()

    pet._hovered = True
    pet._update_animation_interval()
    assert pet._anim_timer.isActive()
    assert pet._anim_timer.interval() == pet.ACTIVE_ANIMATION_INTERVAL_MS

    pet._hovered = False
    pet._bounce_ticks = 3
    pet._update_animation_interval()
    assert pet._anim_timer.isActive()

    pet._bounce_ticks = 0
    pet._update_animation_interval()
    assert not pet._anim_timer.isActive()
    pet.close()


def test_action_button_states_exist_in_both_themes() -> None:
    for theme in ("dark", "light"):
        stylesheet = get_stylesheet(theme)
        assert "QPushButton:focus {" in stylesheet
        assert 'QPushButton[btnRole="secondary"]:focus {' in stylesheet
        assert 'QPushButton[btnRole="icon"]:focus {' in stylesheet
        assert "QPushButton:pressed {" in stylesheet
        assert "QPushButton:disabled {" in stylesheet


def test_toolbar_and_settings_action_icons_are_16px() -> None:
    app = _ensure_qapp()
    window = MainWindow(AppConfig())
    dialog = SettingsDialog(AppConfig(), parent=window)
    save_button = dialog.findChild(QPushButton, "PrimaryButton")

    assert window._pet_btn.iconSize() == QSize(16, 16)
    assert window._refresh_btn.iconSize() == QSize(16, 16)
    assert window._control_panel._reload_btn.iconSize() == QSize(16, 16)
    assert dialog._tabs.iconSize() == QSize(16, 16)
    assert save_button is not None
    assert save_button.iconSize() == QSize(16, 16)

    dialog.close()
    window.close()


def test_config_persistence_and_floating_pet_behavior(tmp_path: Path) -> None:
    _ensure_qapp()

    # 1. Config persistence & clamping
    cfg = AppConfig(
        floating_pet_enabled=True,
        floating_pet_mode="fixed",
        floating_pet_dock_edge="invalid_edge",
        floating_pet_opacity=2.5,
        floating_pet_scale=0.1,
        saved_param_cache={"usb:1": {"razer_dpi": 3200}},
    ).sanitize()
    assert cfg.floating_pet_dock_edge == "right"
    assert cfg.floating_pet_opacity == 1.0
    assert cfg.floating_pet_scale == 0.8

    cfg_path = tmp_path / "cfg.json"
    save_config(cfg, cfg_path)
    loaded = load_config(cfg_path)
    assert loaded.floating_pet_mode == "fixed"
    assert loaded.saved_param_cache == {"usb:1": {"razer_dpi": 3200}}

    # Backward compatibility with old config missing new fields
    old_path = tmp_path / "old_cfg.json"
    old_path.write_text(json.dumps({"poll_interval_sec": 20, "theme": "light"}), encoding="utf-8")
    old_loaded = load_config(old_path)
    assert old_loaded.poll_interval_sec == 20
    assert old_loaded.floating_pet_enabled is True
    assert old_loaded.floating_pet_mode == "edge_dock"

    copied = clone_config(loaded)
    copied.saved_param_cache["usb:1"]["razer_dpi"] = 1600
    assert loaded.saved_param_cache["usb:1"]["razer_dpi"] == 3200

    # 2. Edge snap, auto-peek, clamp & popup position math
    avail = QRect(0, 0, 1920, 1040)
    pt_r, edge_r = compute_edge_snap_target(QRect(1700, 400, 96, 114), avail)
    assert edge_r == "right"
    assert pt_r.x() == 1920 - 96 - 8

    compact_rect = QRect(1816, 400, 40, 48)
    pt_compact, edge_compact = compute_edge_snap_target(
        compact_rect, avail, forced_edge="right"
    )
    assert edge_compact == "right"
    assert pt_compact.x() == 1920 - compact_rect.width() - 8

    pt_l, edge_l = compute_edge_snap_target(QRect(12, 300, 96, 114), avail)
    assert edge_l == "left" and pt_l.x() == 8

    clamped = clamp_rect_to_screen(QRect(5000, -200, 96, 114), avail)
    assert clamped.x() <= 1920 - 96 - 8 and clamped.y() >= 8

    pop_pos = compute_popup_position(QRect(1816, 400, 96, 114), QRect(0, 0, 308, 220).size(), avail)
    assert pop_pos.x() + 308 <= 1816

    # 3. Pet moods, icons, themes & popup rows
    pet = FloatingPetWidget(AppConfig(floating_pet_enabled=True, low_battery_threshold=20))
    assert pet.current_mood() == PetMood.SLEEPING

    pet.update_devices(
        [
            DeviceInfo(
                device_id="usb:m1",
                name="PRO X",
                brand="Logitech",
                category=DeviceCategory.MOUSE,
                connection=ConnectionType.WIRELESS_24G,
                battery_percent=80,
                status=BatteryStatus.DISCHARGING,
            )
        ]
    )
    assert pet.current_mood() == PetMood.HAPPY
    assert pet._popup.row_count() == 1

    pet.update_devices(
        [
            DeviceInfo(
                device_id="usb:m1",
                name="PRO X",
                brand="Logitech",
                category=DeviceCategory.MOUSE,
                connection=ConnectionType.WIRELESS_24G,
                battery_percent=15,
                status=BatteryStatus.DISCHARGING,
            )
        ]
    )
    assert pet.current_mood() == PetMood.LOW_BATTERY

    pet.update_devices(
        [
            DeviceInfo(
                device_id="usb:m1",
                name="PRO X",
                brand="Logitech",
                category=DeviceCategory.MOUSE,
                connection=ConnectionType.WIRELESS_24G,
                battery_percent=40,
                status=BatteryStatus.CHARGING,
            )
        ]
    )
    assert pet.current_mood() == PetMood.CHARGING

    # Vector UI icons & themes
    for name in (
        "refresh",
        "settings",
        "tray_hide",
        "pin",
        "pet",
        "save",
        "undo",
        "bolt",
        "dock_edge",
        "minus",
        "plus",
        "chevron_down",
        "folder",
        "download",
        "cpu",
        "activity",
    ):
        pm = render_ui_pixmap(name, 16, "#E2E8F0")
        assert not pm.isNull()
        assert not render_ui_icon(name, 16, "#0F172A").isNull()

    assert get_palette("dark")["bg"] != get_palette("light")["bg"]
    assert "StickyActionFooter" in get_stylesheet("dark")
    assert "StickyActionFooter" in get_stylesheet("light")

    dlg = SettingsDialog(cfg)
    assert dlg._tabs.count() == 4
    dlg.close()
    pet.close()


def test_toolbar_controls_share_height_and_icon_size() -> None:
    app = _ensure_qapp()
    window = MainWindow(AppConfig(floating_pet_enabled=True))
    window.show()
    app.processEvents()

    buttons = (
        window._pet_btn,
        window._theme_btn,
        window._refresh_btn,
        window._settings_btn,
        window._hide_btn,
    )
    assert all(button.height() == 40 for button in buttons)
    assert window._theme_btn.size() == QSize(40, 40)
    assert window._hide_btn.size() == QSize(40, 40)
    assert all(button.iconSize() == QSize(16, 16) for button in buttons)
    window.close()


def test_pet_settings_save_mode_and_auto_hide_values() -> None:
    _ensure_qapp()
    dialog = SettingsDialog(
        AppConfig(
            floating_pet_enabled=True,
            floating_pet_mode="edge_dock",
            floating_pet_auto_peek=False,
        )
    )
    saved = []
    dialog.config_saved.connect(saved.append)

    dialog._pet_mode_combo.setCurrentIndex(dialog._pet_mode_combo.findData("fixed"))
    dialog._pet_auto_peek_chk.setCheckedNoAnim(True)
    dialog._pet_enabled_chk.setCheckedNoAnim(False)
    dialog._save_and_accept()

    assert saved
    assert saved[0].floating_pet_mode == "fixed"
    assert saved[0].floating_pet_auto_peek is True
    assert saved[0].floating_pet_enabled is False
    dialog.close()


def test_auto_hide_setting_copy_describes_compact_rail() -> None:
    _ensure_qapp()
    dialog = SettingsDialog(AppConfig())
    labels = {label.text() for label in dialog.findChildren(QLabel)}
    dialog_copy = " ".join(labels)

    assert "贴边自动收起桌宠" in dialog_copy
    assert "仅显示设备电量条" in dialog_copy
    assert "悬停电量条可恢复完整桌宠" in dialog_copy
    dialog.close()


def _make_rail_devices(count: int = 3) -> list[DeviceInfo]:
    categories = (
        DeviceCategory.MOUSE,
        DeviceCategory.KEYBOARD,
        DeviceCategory.HEADSET,
        DeviceCategory.OTHER,
    )
    return [
        DeviceInfo(
            device_id=f"bt:rail-{index}",
            name=f"Wireless Device {index}",
            brand="Generic",
            category=categories[index % len(categories)],
            connection=ConnectionType.BLUETOOTH,
            battery_percent=90 - index * 17,
            status=BatteryStatus.DISCHARGING,
        )
        for index in range(count)
    ]


def test_auto_hide_enters_compact_mode_for_all_edges() -> None:
    app = _ensure_qapp()
    for edge, orientation in (
        ("left", "vertical"),
        ("right", "vertical"),
        ("top", "horizontal"),
        ("bottom", "horizontal"),
    ):
        pet = FloatingPetWidget(
            AppConfig(
                floating_pet_enabled=True,
                floating_pet_auto_peek=True,
                floating_pet_mode="edge_dock",
                floating_pet_dock_edge=edge,
            )
        )
        pet.update_devices(_make_rail_devices())
        pet.show()
        app.processEvents()
        pet._peek_timer.stop()
        pet._enter_peek()
        app.processEvents()

        assert pet._compact_mode
        assert pet._rail_layout.orientation == orientation
        assert pet.size() != QSize(pet.BASE_WIDTH, pet.BASE_HEIGHT)
        pet.close()


def test_hovering_compact_rail_restores_full_pet_size() -> None:
    app = _ensure_qapp()

    pet = FloatingPetWidget(
        AppConfig(
            floating_pet_enabled=True,
            floating_pet_auto_peek=True,
            floating_pet_mode="edge_dock",
            floating_pet_dock_edge="right",
        )
    )
    pet.update_devices(_make_rail_devices())
    pet.show()
    app.processEvents()
    pet._peek_timer.stop()
    pet._enter_peek()
    assert pet._compact_mode

    center = QPointF(pet.rect().center())
    global_center = QPointF(pet.mapToGlobal(pet.rect().center()))
    QApplication.sendEvent(pet, QEnterEvent(center, center, global_center))
    app.processEvents()

    assert not pet._compact_mode
    assert pet.size() == QSize(pet.BASE_WIDTH, pet.BASE_HEIGHT)
    pet.close()


def test_compact_device_updates_rebuild_all_rail_items() -> None:
    app = _ensure_qapp()
    pet = FloatingPetWidget(
        AppConfig(
            floating_pet_enabled=True,
            floating_pet_auto_peek=True,
            floating_pet_mode="edge_dock",
            floating_pet_dock_edge="left",
        )
    )
    pet.show()
    app.processEvents()
    pet._peek_timer.stop()
    pet._enter_peek()
    pet.update_devices(_make_rail_devices(5))

    assert pet._compact_mode
    assert len(pet._rail_layout.item_rects) == 5
    pet.close()


def test_fixed_mode_and_auto_peek_off_keep_full_pet() -> None:
    _ensure_qapp()
    for config in (
        AppConfig(
            floating_pet_enabled=True,
            floating_pet_auto_peek=True,
            floating_pet_mode="fixed",
        ),
        AppConfig(
            floating_pet_enabled=True,
            floating_pet_auto_peek=False,
            floating_pet_mode="edge_dock",
        ),
    ):
        pet = FloatingPetWidget(config)
        pet._enter_peek()
        assert not pet._compact_mode
        assert pet.size() == QSize(pet.BASE_WIDTH, pet.BASE_HEIGHT)
        pet.close()


def test_disabling_pet_hides_compact_rail_and_popup() -> None:
    app = _ensure_qapp()
    pet = FloatingPetWidget(
        AppConfig(
            floating_pet_enabled=True,
            floating_pet_auto_peek=True,
            floating_pet_mode="edge_dock",
        )
    )
    pet.show()
    app.processEvents()
    pet._peek_timer.stop()
    pet._enter_peek()
    pet._popup.show()
    pet.set_enabled(False)

    assert not pet.isVisible()
    assert not pet._popup.isVisible()
    assert not pet._compact_mode
    pet.close()


def test_compact_edge_position_handles_negative_origin_display() -> None:
    avail = QRect(-1600, -200, 1600, 900)
    compact_size = QSize(40, 48)
    for edge in ("left", "right", "top", "bottom"):
        target, snapped_edge = compute_edge_snap_target(
            QRect(-1000, 100, compact_size.width(), compact_size.height()),
            avail,
            forced_edge=edge,
        )
        result = QRect(target, compact_size)

        assert snapped_edge == edge
        assert avail.contains(result)


def test_saved_position_selects_negative_origin_display() -> None:
    left_screen = QRect(-1600, -100, 1600, 900)
    left_available = QRect(-1600, -100, 1600, 860)
    primary_screen = QRect(0, 0, 1920, 1080)
    primary_available = QRect(0, 0, 1920, 1040)
    screens = [
        (primary_screen, primary_available),
        (left_screen, left_available),
    ]
    saved_window = QRect(-1510, 360, 96, 114)

    selected = select_available_geometry_for_rect(
        saved_window,
        screens,
        primary_available,
    )

    assert selected == left_available


def test_battery_rail_layout_orients_cells_for_all_edges() -> None:
    from src.ui.pet_battery_rail import compute_battery_rail_layout

    for edge in ("left", "right"):
        layout = compute_battery_rail_layout(edge, 3, QSize(800, 600))
        assert layout.orientation == "vertical"
        assert len(layout.item_rects) == 3
        assert layout.item_rects[0].center().y() < layout.item_rects[1].center().y()

    for edge in ("top", "bottom"):
        layout = compute_battery_rail_layout(edge, 3, QSize(800, 600))
        assert layout.orientation == "horizontal"
        assert len(layout.item_rects) == 3
        assert layout.item_rects[0].center().x() < layout.item_rects[1].center().x()


def test_battery_rail_layout_wraps_without_clipping_devices() -> None:
    from PyQt6.QtCore import QRectF

    from src.ui.pet_battery_rail import compute_battery_rail_layout

    layout = compute_battery_rail_layout("right", 12, QSize(120, 160))
    bounds = QRectF(0, 0, layout.size.width(), layout.size.height())

    assert len(layout.item_rects) == 12
    assert layout.size.width() <= 120
    assert layout.size.height() <= 160
    assert all(bounds.contains(item_rect) for item_rect in layout.item_rects)


def test_battery_rail_draws_missing_battery_and_empty_state() -> None:
    _ensure_qapp()
    from PyQt6.QtCore import QRectF
    from PyQt6.QtGui import QImage, QPainter

    from src.ui.pet_battery_rail import compute_battery_rail_layout, draw_battery_rail

    device = DeviceInfo(
        device_id="bt:headset",
        name="Wireless Headset",
        brand="Generic",
        category=DeviceCategory.HEADSET,
        connection=ConnectionType.BLUETOOTH,
        battery_percent=None,
        status=BatteryStatus.UNKNOWN,
    )

    for devices in ([device], []):
        layout = compute_battery_rail_layout("left", len(devices), QSize(600, 800))
        image = QImage(
            layout.size.width(),
            layout.size.height(),
            QImage.Format.Format_ARGB32_Premultiplied,
        )
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        draw_battery_rail(
            painter,
            QRectF(0, 0, layout.size.width(), layout.size.height()),
            devices,
            layout,
            "dark",
        )
        painter.end()
        assert any(
            image.pixelColor(x, y).alpha() > 0
            for y in range(image.height())
            for x in range(image.width())
        )
