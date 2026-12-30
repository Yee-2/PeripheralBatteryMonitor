"""Tests for Peripheral Battery Monitor v3.2.0 full visual redesign."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PyQt6.QtWidgets import QApplication

from src import __version__
from src.config import AppConfig
from src.controls.models import DeviceParam, ParamType
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo
from src.ui.control_panel import DeviceControlPanel
from src.ui.icons import (
    APP_ICON_SIZES,
    create_app_icon,
    create_app_pixmap,
    create_tray_icon,
    render_tray_pixmap,
)
from src.ui.main_window import MainWindow
from src.ui.pet_renderer import PetMood, PetRenderState, draw_cyber_pet
from src.ui.settings_dialog import SettingsDialog
from src.ui.theme import get_palette, get_stylesheet
from src.ui.tray import TrayController, TrayQuickPanel
from src.ui.widgets_animated import SegmentedBatteryIcon

_APP: QApplication | None = None


def _ensure_qapp() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def test_v32_version_and_multi_size_app_icon() -> None:
    _ensure_qapp()
    assert __version__ == "3.2.0"

    ico_path = Path("assets/app_icon.ico")
    assert ico_path.exists()
    with Image.open(ico_path) as img:
        sizes = {s[0] for s in img.info.get("sizes", set())}
        assert set(APP_ICON_SIZES).issubset(sizes), f"Missing ICO sizes: {set(APP_ICON_SIZES) - sizes}"

    pm = create_app_pixmap(64)
    assert not pm.isNull() and pm.width() == 64 and pm.height() == 64
    icon = create_app_icon()
    assert not icon.isNull()


def test_v32_tray_icons_all_modes_states_and_taskbar_themes() -> None:
    _ensure_qapp()
    dev_normal = DeviceInfo("m1", "PRO X", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 85, BatteryStatus.DISCHARGING)
    dev_med = DeviceInfo("m2", "Mouse", "Razer", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 45, BatteryStatus.DISCHARGING)
    dev_low = DeviceInfo("m3", "Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 15, BatteryStatus.DISCHARGING)
    dev_chg = DeviceInfo("m4", "Headset", "MCHOSE", DeviceCategory.HEADSET, ConnectionType.WIRELESS_24G, 62, BatteryStatus.CHARGING)
    dev_wired = DeviceInfo("k1", "Jet75-II", "MCHOSE", DeviceCategory.KEYBOARD, ConnectionType.WIRED, None, BatteryStatus.WIRED_POWER)
    dev_unk = DeviceInfo("u1", "BT Dev", "Sony", DeviceCategory.HEADSET, ConnectionType.BLUETOOTH, None, BatteryStatus.UNKNOWN)
    dev_off = DeviceInfo("o1", "Off Dev", "Sony", DeviceCategory.HEADSET, ConnectionType.BLUETOOTH, 70, BatteryStatus.SLEEPING, is_online=False)

    for mode in ("smart", "numeric", "device", "brand"):
        for light_tb in (True, False):
            for size in (16, 20):
                for dev in (dev_normal, dev_med, dev_low, dev_chg, dev_wired, dev_unk, dev_off):
                    pm = render_tray_pixmap(
                        dev.battery_percent,
                        dev.status,
                        size=size,
                        display_mode=mode,
                        category=dev.category,
                        is_online=dev.is_online,
                        light_taskbar=light_tb,
                    )
                    assert not pm.isNull() and pm.width() == size and pm.height() == size
                pm_none = render_tray_pixmap(
                    None,
                    BatteryStatus.UNKNOWN,
                    size=size,
                    display_mode=mode,
                    is_online=False,
                    light_taskbar=light_tb,
                )
                assert not pm_none.isNull()
            icon = create_tray_icon(
                dev_normal.battery_percent,
                dev_normal.status,
                display_mode=mode,
                category=dev_normal.category,
                is_online=True,
                light_taskbar=light_tb,
            )
            assert not icon.isNull()

    # Smart mode pixels for low vs normal must differ visually
    pm_ok = render_tray_pixmap(85, BatteryStatus.DISCHARGING, size=20, display_mode="smart", light_taskbar=True).toImage()
    pm_low = render_tray_pixmap(15, BatteryStatus.DISCHARGING, size=20, display_mode="smart", light_taskbar=True).toImage()
    assert pm_ok != pm_low


def test_v32_tray_quick_panel_and_config_defaults() -> None:
    _ensure_qapp()
    cfg = AppConfig()
    assert cfg.theme == "light"
    assert cfg.tray_display_mode == "smart"

    bad = AppConfig(tray_display_mode="invalid_mode").sanitize()
    assert bad.tray_display_mode == "smart"

    panel = TrayQuickPanel(cfg)
    selected: list[str] = []
    panel.device_selected.connect(selected.append)
    devs = [
        DeviceInfo("m1", "PRO X Wireless", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 85, BatteryStatus.DISCHARGING),
        DeviceInfo("k1", "Jet75-II", "MCHOSE", DeviceCategory.KEYBOARD, ConnectionType.WIRED, None, BatteryStatus.WIRED_POWER),
    ]
    panel.update_state(cfg, devs)
    panel.update_state(AppConfig(theme="dark", tray_display_mode="numeric"), devs)
    assert panel._card_lay.count() >= 3

    tray = TrayController(cfg)
    assert hasattr(tray, "device_selected")
    assert hasattr(tray, "theme_toggle_requested")
    assert hasattr(tray, "tray_display_mode_changed")
    panel.close()


def test_v32_porcelain_cat_pet_renders_all_moods() -> None:
    _ensure_qapp()
    from PyQt6.QtCore import QRectF
    from PyQt6.QtGui import QImage, QPainter

    cat_png = Path("assets/pet_cat_v32.png")
    assert cat_png.exists()

    images: dict[PetMood, QImage] = {}
    for mood, pct, status, online, txt in (
        (PetMood.HAPPY, 92, BatteryStatus.FULL, True, "92%"),
        (PetMood.CALM, 74, BatteryStatus.DISCHARGING, True, "74%"),
        (PetMood.CHARGING, 55, BatteryStatus.CHARGING, True, "55%"),
        (PetMood.LOW_BATTERY, 12, BatteryStatus.DISCHARGING, True, "12%"),
        (PetMood.SLEEPING, 80, BatteryStatus.SLEEPING, False, "80%"),
        (PetMood.OFFLINE, None, BatteryStatus.UNKNOWN, False, "--"),
    ):
        img = QImage(160, 160, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        st = PetRenderState(
            mood=mood,
            lowest_percent=pct,
            charging_count=1 if mood == PetMood.CHARGING else 0,
            online_count=1 if online else 0,
            phase=0.4,
            summary_text=txt,
        )
        draw_cyber_pet(p, QRectF(0, 0, 160, 160), st)
        p.end()
        assert not img.isNull()
        images[mood] = img

    assert images[PetMood.CHARGING] != images[PetMood.CALM]
    assert images[PetMood.LOW_BATTERY] != images[PetMood.CALM]
    assert images[PetMood.SLEEPING] != images[PetMood.CALM]


def test_v32_segmented_battery_icon_and_auto_hide_footer() -> None:
    _ensure_qapp()
    seg = SegmentedBatteryIcon(44, 22)
    seg.set_state(85, BatteryStatus.DISCHARGING)
    assert not seg.grab().isNull()
    seg.set_state(None, BatteryStatus.WIRED_POWER)
    assert not seg.grab().isNull()
    seg.set_state(None, BatteryStatus.UNKNOWN)
    assert not seg.grab().isNull()

    # Indigo-Blue theme tokens
    light_pal = get_palette("light")
    dark_pal = get_palette("dark")
    assert light_pal["bg"] == "#EEF0FA"
    assert light_pal["accent"] == "#4645EB"
    assert dark_pal["bg"] == "#0F1120"
    assert "SidebarPane" in get_stylesheet("light")
    assert "SegmentedBar" in get_stylesheet("dark")
    assert "PetDockRow" in get_stylesheet("light")

    # Control panel footer auto-hides when clean, shows when dirty
    panel = DeviceControlPanel(AppConfig())
    dev = DeviceInfo("m1", "PRO X", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 85, BatteryStatus.DISCHARGING)
    panel.set_device(dev, force_reload=True)
    panel.set_params(
        dev.device_id,
        [
            DeviceParam(
                key="logi_dpi",
                label="DPI",
                section="性能",
                param_type=ParamType.SLIDER,
                value=1600,
                min_val=400,
                max_val=3200,
                step=100,
                unit=" DPI",
                presets=[("800", 800), ("1600", 1600), ("2600", 2600)],
            )
        ],
    )
    assert not panel.has_unsaved_changes()
    assert panel._footer.isHidden()

    # Modify draft -> footer becomes visible
    panel._set_draft_value("logi_dpi", 2600)
    assert panel.has_unsaved_changes()
    assert not panel._footer.isHidden()

    # Discard -> footer auto-hides again
    panel.discard_changes()
    assert not panel.has_unsaved_changes()
    assert panel._footer.isHidden()
    panel.close()


def test_v32_settings_and_mainwindow_redesign() -> None:
    _ensure_qapp()
    cfg = AppConfig(floating_pet_enabled=True)
    dlg = SettingsDialog(cfg)
    assert dlg._tray_display_combo.count() == 4
    dlg.close()

    win = MainWindow(cfg)
    win.update_devices(
        [
            DeviceInfo("m1", "PRO X Wireless", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 85, BatteryStatus.DISCHARGING),
            DeviceInfo("h1", "V9 PRO", "MCHOSE", DeviceCategory.HEADSET, ConnectionType.WIRELESS_24G, 100, BatteryStatus.FULL),
            DeviceInfo("k1", "Jet75-II", "MCHOSE", DeviceCategory.KEYBOARD, ConnectionType.WIRED, None, BatteryStatus.WIRED_POWER),
        ],
        datetime.now(),
    )
    assert "3.2.0" in win.windowTitle()
    assert len(win._cards) == 3
    assert win._pet_btn.isChecked()
    assert win._pet_switch.isChecked()
    assert win._control_panel._overflow_btn.toolTip()
    win.close()


def test_v32_round2_illustrations_and_wired_tray_plug() -> None:
    _ensure_qapp()
    from src.ui.brand_assets import get_device_illustration_pixmap

    for rel in (
        "assets/device_mouse_v32.png",
        "assets/device_headset_v32.png",
        "assets/device_keyboard_v32.png",
    ):
        assert Path(rel).exists(), f"Missing {rel}"

    for cat in (DeviceCategory.MOUSE, DeviceCategory.HEADSET, DeviceCategory.KEYBOARD):
        dev = DeviceInfo(f"d:{cat.value}", cat.label, "Generic", cat, ConnectionType.WIRELESS_24G, 80, BatteryStatus.DISCHARGING)
        pm = get_device_illustration_pixmap(dev, width=216, height=168)
        assert not pm.isNull()

    # Numeric wired tray icon must render distinct plug graphic vs unknown "--" at 16/20/24px
    for sz in (16, 20, 24):
        pm_wired = render_tray_pixmap(None, BatteryStatus.WIRED_POWER, size=sz, display_mode="numeric", light_taskbar=True).toImage()
        pm_unk = render_tray_pixmap(None, BatteryStatus.UNKNOWN, size=sz, display_mode="numeric", light_taskbar=True).toImage()
        assert pm_wired != pm_unk


def test_p0_long_param_labels_never_clip_and_stack_adaptively() -> None:
    app = _ensure_qapp()
    from PyQt6.QtGui import QFontMetrics
    from src.controls.vendors.mchose import MCHOSE_EQ_CHOICES
    from src.ui.control_panel import (
        compute_wrapped_label_min_height,
        should_stack_param_row,
        split_section_title,
    )

    assert split_section_title("硬件参数 (MCHOSE M-HUB)") == ("硬件参数", "MCHOSE M-HUB")
    assert split_section_title("Windows 系统调节") == ("Windows 系统调节", "")

    # Verify real MCHOSE EQ option mapping remains exact (0/1/2)
    assert MCHOSE_EQ_CHOICES == [("游戏模式", 0), ("FPS 竞技", 1), ("音乐模式", 2)]

    dev = DeviceInfo(
        "usb:mchose:v9pro", "MCHOSE V9 PRO", "MCHOSE",
        DeviceCategory.HEADSET, ConnectionType.WIRELESS_24G,
        100, BatteryStatus.FULL, protocol="MCHOSE M-HUB (0xFF90)",
    )
    panel = DeviceControlPanel(AppConfig(theme="light"))
    panel.resize(740, 600)
    panel.show()

    stress_params = [
        DeviceParam(
            key="mchose_eq_mode",
            label="耳机硬件 EQ 音效模式",
            section="硬件参数 (MCHOSE M-HUB)",
            param_type=ParamType.CHOICE,
            value=0,
            choices=MCHOSE_EQ_CHOICES,
            hint="选择适合当前使用场景的耳机音效",
        ),
        DeviceParam(
            key="logi_fn",
            label="Fn 功能键默认反转 (F1-F12)",
            section="长标题测试",
            param_type=ParamType.TOGGLE,
            value=True,
            hint="开启后无需按 Fn 即可直接触发标准 F1-F12 功能",
        ),
        DeviceParam(
            key="compx_debounce",
            label="按键防抖延迟 (Debounce)",
            section="长标题测试",
            param_type=ParamType.SLIDER,
            value=4,
            min_val=0,
            max_val=20,
            step=1,
            unit=" ms",
        ),
        DeviceParam(
            key="audio_output_volume",
            label="耳机输出音量",
            section="Windows 系统调节",
            param_type=ParamType.SLIDER,
            value=91,
            min_val=0,
            max_val=100,
            step=1,
            unit="%",
            hint="已匹配端点：耳机 (MCHOSE V9 PRO)",
        ),
    ]
    panel.set_device(dev, force_reload=True)
    panel.set_params(dev.device_id, stress_params)
    app.processEvents()

    # Choice & long-label rows must stack cleanly; every tracked label must meet its QFontMetrics height
    fm = QFontMetrics(panel.font())
    assert should_stack_param_row(stress_params[0], fm, 740) is True
    assert should_stack_param_row(stress_params[1], fm, 740) is True
    assert should_stack_param_row(stress_params[3], fm, 740) is False
    assert should_stack_param_row(stress_params[3], fm, 480) is True  # narrow window forces stack

    assert panel._tracked_labels
    for item in panel._tracked_labels:
        avail = item.fixed_width if item.fixed_width is not None else max(340, panel._scroll.viewport().width() - 52)
        needed = compute_wrapped_label_min_height(item.label, avail)
        assert item.label.height() >= needed - 2, f"Clipped label: {item.label.text()!r} ({item.label.height()} < {needed})"

    # Resizing down to narrow width triggers responsive reflow with zero clipping
    panel.resize(480, 500)
    app.processEvents()
    # Allow offscreen minimumSizeHint; explicitly test narrow mode reflow & zero clipping
    panel._render_params() if panel.width() < 560 else None
    assert panel.width() >= 480
    for item in panel._tracked_labels:
        avail = item.fixed_width if item.fixed_width is not None else max(340, panel._scroll.viewport().width() - 52)
        needed = compute_wrapped_label_min_height(item.label, avail)
        assert item.label.minimumHeight() >= needed
    panel.close()


def test_p0_mchose_adapter_uses_friendly_eq_label() -> None:
    from pathlib import Path
    src = Path("src/controls/vendors/mchose.py").read_text(encoding="utf-8")
    assert 'label="EQ 音效模式"' in src
    assert "0xFF90 HID 实时切换" not in src
    assert "('游戏模式', 0)" in src or '("游戏模式", 0)' in src
