"""Comprehensive tests for Peripheral Battery Monitor v3.1.0 features and bug fixes."""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication

from src import __version__
from src.backends.bt_ble_gatt import _BleFailureTracker
from src.backends.hid_transport import device_io_guard, get_device_lock
from src.config import AppConfig, export_config, import_config, load_config, reset_config
from src.core.diagnostics import mask_mac, sanitize_diagnostics
from src.core.history import BatteryHistoryStore
from src.core.monitor import DeviceStateManager, is_in_quiet_hours, merge_backend_devices
from src.core.status import describe_device_battery, format_remaining_time, format_voltage
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo
from src.ui.control_panel import DeviceControlPanel
from src.ui.device_card import DeviceCard
from src.ui.floating_pet import FloatingPetWidget, _PetDeviceRow
from src.ui.history_chart import BatteryHistoryChart
from src.ui.main_window import MainWindow
from src.ui.pet_battery_rail import compute_battery_rail_layout
from src.ui.settings_dialog import SettingsDialog
from src.ui.tray import TrayController

_APP: QApplication | None = None


def _ensure_qapp() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def test_version_bumped_to_310() -> None:
    assert __version__ == "3.1.0"


def test_unified_battery_status_truth_table() -> None:
    # 1. Normal battery reading
    d_ok = DeviceInfo("d1", "Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 86, BatteryStatus.DISCHARGING)
    r_ok = describe_device_battery(d_ok)
    assert r_ok.primary_text == "86%" and r_ok.show_bar and r_ok.show_pin and not r_ok.is_warning

    # 2. Zero battery -> explicit 0% + low-battery warning
    d_zero = DeviceInfo("d2", "Headset", "Sony", DeviceCategory.HEADSET, ConnectionType.BLUETOOTH, 0, BatteryStatus.DISCHARGING)
    r_zero = describe_device_battery(d_zero)
    assert r_zero.primary_text == "0%" and r_zero.is_warning and "低电量" in r_zero.status_text

    # 3. Wireless/BT device with battery None -> MUST show unknown, NEVER wired
    d_bt_unk = DeviceInfo("d3", "BT Buds", "Apple", DeviceCategory.HEADSET, ConnectionType.BLUETOOTH, None, BatteryStatus.UNKNOWN)
    r_bt_unk = describe_device_battery(d_bt_unk)
    assert r_bt_unk.is_unknown and not r_bt_unk.is_wired
    assert "有线" not in r_bt_unk.primary_text
    assert "未知" in r_bt_unk.primary_text

    d_24g_unk = DeviceInfo("d4", "2.4G Mouse", "Generic", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, None, BatteryStatus.UNKNOWN)
    r_24g_unk = describe_device_battery(d_24g_unk)
    assert r_24g_unk.is_unknown and not r_24g_unk.is_wired and "有线" not in r_24g_unk.primary_text

    # 4. Confirmed wired power
    d_wired = DeviceInfo("d5", "Wired Kbd", "Keychron", DeviceCategory.KEYBOARD, ConnectionType.WIRED, None, BatteryStatus.WIRED_POWER)
    r_wired = describe_device_battery(d_wired)
    assert r_wired.is_wired and r_wired.primary_text == "有线供电" and not r_wired.show_bar

    # 5. Sleeping with cached battery
    d_sleep = DeviceInfo("d6", "Sleep Mouse", "Razer", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 45, BatteryStatus.SLEEPING, is_online=False)
    r_sleep = describe_device_battery(d_sleep)
    assert r_sleep.is_sleeping and r_sleep.primary_text == "45%" and "缓存" in r_sleep.status_text

    # 6. Disconnected / offline
    d_off = DeviceInfo("d7", "Gone Headset", "HyperX", DeviceCategory.HEADSET, ConnectionType.BLUETOOTH, 70, BatteryStatus.DISCHARGING, is_online=False)
    r_off = describe_device_battery(d_off)
    assert r_off.is_offline and r_off.primary_text == "离线" and not r_off.show_bar


def test_device_card_pet_row_and_tray_never_mislabel_wireless_as_wired() -> None:
    _ensure_qapp()
    unknown_bt = DeviceInfo(
        device_id="bt:unknown1",
        name="Mystery BT Headset",
        brand="Sony",
        category=DeviceCategory.HEADSET,
        connection=ConnectionType.BLUETOOTH,
        battery_percent=None,
        status=BatteryStatus.UNKNOWN,
        is_online=True,
    )
    card = DeviceCard(unknown_bt, display_name=unknown_bt.name)
    assert "有线" not in card._pct_lbl.text()
    assert "未知" in card._pct_lbl.text()

    row = _PetDeviceRow(unknown_bt, unknown_bt.name, "", "dark")
    assert "有线" not in row._pct_lbl.text()
    assert row._pct_lbl.text() == "--"

    tray = TrayController(AppConfig())
    tray.update_devices([unknown_bt])
    assert "有线" not in tray._tray.toolTip()
    assert "未知" in tray._tray.toolTip()

    card.close()
    row.close()


def test_battery_history_store_throttle_prune_and_eta(tmp_path: Path) -> None:
    hist_path = tmp_path / "battery_history.json"
    store = BatteryHistoryStore(path=hist_path, retention_days=7, min_sample_interval_sec=300.0, autosave=False)

    dev = DeviceInfo("usb:m1", "Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 80, BatteryStatus.DISCHARGING)
    base_ts = time.time() - 10_000.0

    # First sample recorded
    assert store.record_devices([dev], now_ts=base_ts) == 1
    # Unchanged reading within 5 min is throttled
    assert store.record_devices([dev], now_ts=base_ts + 60.0) == 0
    # Insufficient data -> "数据积累中"
    s0 = store.summarize("usb:m1", window_hours=24, current_percent=80, current_status=BatteryStatus.DISCHARGING, now_ts=base_ts + 120.0)
    assert not s0.has_enough_data and s0.estimated_text == "数据积累中"

    # Simulate charging at t=1800s then discharging 80 -> 70 over 2 hours
    d_chg = DeviceInfo("usb:m1", "Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 80, BatteryStatus.CHARGING)
    assert store.record_devices([d_chg], now_ts=base_ts + 600.0) == 1
    d_80 = DeviceInfo("usb:m1", "Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 80, BatteryStatus.DISCHARGING)
    d_75 = DeviceInfo("usb:m1", "Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 75, BatteryStatus.DISCHARGING)
    d_70 = DeviceInfo("usb:m1", "Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 70, BatteryStatus.DISCHARGING)
    store.record_devices([d_80], now_ts=base_ts + 1000.0)
    store.record_devices([d_75], now_ts=base_ts + 4600.0)
    store.record_devices([d_70], now_ts=base_ts + 8200.0)

    store.save(force=True)
    assert hist_path.exists()

    # Reload from disk
    store2 = BatteryHistoryStore(path=hist_path, retention_days=7, autosave=False)
    summary = store2.summarize("usb:m1", window_hours=24, current_percent=70, current_status=BatteryStatus.DISCHARGING, now_ts=base_ts + 8200.0)
    assert summary.has_enough_data
    assert summary.avg_drain_per_hour is not None and 4.5 <= summary.avg_drain_per_hour <= 5.5
    assert summary.estimated_hours_left is not None and 12.0 <= summary.estimated_hours_left <= 16.0
    assert summary.last_charged_at is not None
    assert summary.total_drain_pct == 10.0
    assert "小时" in summary.estimated_text

    assert format_voltage(3950) == "3950 mV (3.95 V)"
    assert format_voltage(None) == "未知"
    assert format_remaining_time(None) == "数据积累中"


def test_diagnostics_sanitization() -> None:
    assert mask_mac("AA:BB:CC:DD:EE:FF") == "AA:BB:**:**:EE:FF"
    raw = {
        "bt_address": "11:22:33:44:55:66",
        "serial": "SN123456789",
        "instance_id": r"BTHENUM\DEV_112233445566\8&1234",
        "name": "WH-1000XM5",
    }
    san = sanitize_diagnostics(raw)
    assert san["bt_address"] == "11:22:**:**:55:66"
    assert san["serial"] == "***REDACTED***"
    assert "3344" not in san["instance_id"]
    assert san["name"] == "WH-1000XM5"


def test_merge_backend_preserves_voltage_and_firmware() -> None:
    pnp = DeviceInfo(
        "bt:AABBCCDDEEFF", "MX Master 3S", "Logitech", DeviceCategory.MOUSE,
        ConnectionType.BLUETOOTH, 60, BatteryStatus.DISCHARGING,
        voltage_mv=3920, bt_address="AA:BB:CC:DD:EE:FF",
        extra={"firmware_version": "22.01.0008"},
    )
    ble = DeviceInfo(
        "bt:AABBCCDDEEFF", "MX Master 3S", "Logitech", DeviceCategory.MOUSE,
        ConnectionType.BLUETOOTH, 62, BatteryStatus.DISCHARGING,
        protocol="BLE GATT (0x180F)", bt_address="AA:BB:CC:DD:EE:FF",
    )
    merged = merge_backend_devices([pnp], [ble], [])
    assert len(merged) == 1
    assert merged[0].battery_percent == 62
    assert merged[0].voltage_mv == 3920
    assert merged[0].extra.get("firmware_version") == "22.01.0008"


def test_smart_alerts_and_quiet_hours() -> None:
    # Quiet hours overnight wrap (23:00 -> 08:00)
    assert is_in_quiet_hours(datetime(2026, 12, 30, 23, 30), enabled=True, start_hhmm="23:00", end_hhmm="08:00")
    assert is_in_quiet_hours(datetime(2026, 12, 30, 7, 15), enabled=True, start_hhmm="23:00", end_hhmm="08:00")
    assert not is_in_quiet_hours(datetime(2026, 12, 30, 14, 0), enabled=True, start_hhmm="23:00", end_hhmm="08:00")
    assert not is_in_quiet_hours(datetime(2026, 12, 30, 23, 30), enabled=False, start_hhmm="23:00", end_hhmm="08:00")

    mgr = DeviceStateManager(notify_cooldown_seconds=600.0, event_cooldown_seconds=60.0)
    d_chg = DeviceInfo("u1", "Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 95, BatteryStatus.CHARGING)
    d_full = DeviceInfo("u1", "Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 100, BatteryStatus.FULL)
    d_off = DeviceInfo("u1", "Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 100, BatteryStatus.SLEEPING, is_online=False)

    # First call sets baseline without spamming
    assert mgr.check_smart_alerts([d_chg], notify_full_charge=True, notify_disconnect=True, notify_reconnect=True, now_monotonic=10.0) == []
    # Charging -> FULL triggers full_charge alert
    a_full = mgr.check_smart_alerts([d_full], notify_full_charge=True, now_monotonic=20.0)
    assert len(a_full) == 1 and a_full[0].kind == "full_charge"
    # Online -> SLEEPING triggers disconnect alert
    a_disc = mgr.check_smart_alerts([d_off], notify_disconnect=True, now_monotonic=30.0)
    assert len(a_disc) == 1 and a_disc[0].kind == "disconnect"
    # Suppressed during quiet hours
    a_quiet = mgr.check_smart_alerts([d_full], notify_reconnect=True, quiet_hours=True, now_monotonic=100.0)
    assert a_quiet == []
    # Reconnect transition after baseline updated
    mgr.check_smart_alerts([d_off], notify_reconnect=True, now_monotonic=110.0)
    a_reconn = mgr.check_smart_alerts([d_full], notify_reconnect=True, now_monotonic=120.0)
    assert len(a_reconn) == 1 and a_reconn[0].kind == "reconnect"


def test_config_v31_export_import_reset_and_backwards_compat(tmp_path: Path) -> None:
    legacy_path = tmp_path / "v304.json"
    legacy_path.write_text(json.dumps({"poll_interval_sec": 20, "theme": "light"}), encoding="utf-8")
    loaded = load_config(legacy_path)
    assert loaded.poll_interval_sec == 20 and loaded.theme == "light"
    assert loaded.pet_rail_layout == "auto" and loaded.hidden_device_ids == []

    cfg = AppConfig(
        poll_interval_sec=30,
        quiet_hours_enabled=True,
        quiet_hours_start="22:30",
        quiet_hours_end="07:00",
        low_power_mode=True,
        hidden_device_ids=["d1", "d1", ""],
        favorite_device_ids=["d2"],
        pet_rail_layout="horizontal",
    ).sanitize()
    assert cfg.hidden_device_ids == ["d1"]

    exp_path = tmp_path / "backup.json"
    export_config(cfg, exp_path)
    imp = import_config(exp_path)
    assert imp.poll_interval_sec == 30 and imp.quiet_hours_start == "22:30" and imp.pet_rail_layout == "horizontal"

    fresh = reset_config()
    assert fresh.poll_interval_sec == 15 and fresh.pet_rail_layout == "auto"


def test_hid_lock_and_ble_failure_backoff() -> None:
    lock_a1 = get_device_lock("USB\\VID_046D&PID_C547\\1")
    lock_a2 = get_device_lock("usb\\vid_046d&pid_c547\\1")
    lock_b = get_device_lock("USB\\VID_1532&PID_00C0\\2")
    assert lock_a1 is lock_a2 and lock_a1 is not lock_b
    assert isinstance(lock_a1, type(threading.RLock()))
    with device_io_guard("USB\\VID_046D&PID_C547\\1"):
        # Re-entrant safe
        with device_io_guard("USB\\VID_046D&PID_C547\\1"):
            pass

    tracker = _BleFailureTracker(base_sec=30.0, max_sec=120.0)
    assert not tracker.should_skip("ble:1", now_mono=100.0)
    tracker.record_failure("ble:1", now_mono=100.0)
    assert tracker.should_skip("ble:1", now_mono=120.0)
    assert not tracker.should_skip("ble:1", now_mono=131.0)
    tracker.record_success("ble:1")
    assert not tracker.should_skip("ble:1", now_mono=132.0)


def test_mainwindow_favorites_ordering_hidden_and_search(tmp_path: Path) -> None:
    _ensure_qapp()
    cfg = AppConfig(
        floating_pet_enabled=False,
        favorite_device_ids=["d2"],
        hidden_device_ids=["d3"],
    )
    store = BatteryHistoryStore(path=tmp_path / "h.json", autosave=False)
    win = MainWindow(cfg, history_store=store)
    devs = [
        DeviceInfo("d1", "Alpha Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 80, BatteryStatus.DISCHARGING),
        DeviceInfo("d2", "Beta Headset", "Sony", DeviceCategory.HEADSET, ConnectionType.BLUETOOTH, 50, BatteryStatus.DISCHARGING),
        DeviceInfo("d3", "Hidden Kbd", "Keychron", DeviceCategory.KEYBOARD, ConnectionType.WIRED, None, BatteryStatus.WIRED_POWER),
    ]
    win.update_devices(devs, datetime.now())
    visible = win._visible_devices()
    assert [d.device_id for d in visible] == ["d2", "d1"]

    win._search_input.setText("sony")
    assert list(win._cards.keys()) == ["d2"]
    win._search_input.clear()
    assert set(win._cards.keys()) == {"d1", "d2"}
    win.close()


def test_control_panel_subtabs_history_chart_and_info(tmp_path: Path) -> None:
    _ensure_qapp()
    store = BatteryHistoryStore(path=tmp_path / "h.json", autosave=False)
    dev = DeviceInfo(
        "usb:m1", "PRO X", "Logitech", DeviceCategory.MOUSE,
        ConnectionType.WIRELESS_24G, 75, BatteryStatus.DISCHARGING,
        voltage_mv=3980, protocol="HID++ 2.0", vid=0x046D, pid=0xC547,
        extra={"firmware_version": "25.0.12"},
    )
    store.record_devices([dev], now_ts=time.time() - 3600.0)
    store.record_devices([DeviceInfo("usb:m1", "PRO X", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 72, BatteryStatus.DISCHARGING)], now_ts=time.time())
    panel = DeviceControlPanel(AppConfig(), history_store=store)
    panel.resize(620, 680)
    panel.set_device(dev, force_reload=False)

    assert len(panel._subtab_btns) == 3
    panel._switch_subtab(1)
    assert panel._stack.currentIndex() == 1
    assert isinstance(panel._history_chart, BatteryHistoryChart)
    # Exercise real QPainter rendering on chart (guards against PyQt6 QFont type regressions)
    pm_chart = panel._history_chart.grab()
    assert not pm_chart.isNull()
    panel._switch_subtab(2)
    assert panel._stack.currentIndex() == 2
    assert panel._info_table.rowCount() >= 10
    panel.close()


def test_pet_rail_layout_modes_and_low_power_mode() -> None:
    app = _ensure_qapp()
    # Explicit horizontal override on right edge
    layout_h = compute_battery_rail_layout("right", 3, QSize(400, 400), scale=1.0, layout_mode="horizontal")
    assert layout_h.orientation == "horizontal"
    # Explicit vertical override on bottom edge
    layout_v = compute_battery_rail_layout("bottom", 3, QSize(400, 400), scale=1.0, layout_mode="vertical")
    assert layout_v.orientation == "vertical"

    cfg = AppConfig(floating_pet_enabled=True, low_power_mode=True, pet_device_ids=["d1"])
    pet = FloatingPetWidget(cfg)
    pet.update_devices([
        DeviceInfo("d1", "Shown Mouse", "Logitech", DeviceCategory.MOUSE, ConnectionType.WIRELESS_24G, 80, BatteryStatus.DISCHARGING),
        DeviceInfo("d2", "Filtered Headset", "Sony", DeviceCategory.HEADSET, ConnectionType.BLUETOOTH, 60, BatteryStatus.DISCHARGING),
    ])
    pet.show()
    app.processEvents()
    assert [d.device_id for d in pet._pet_visible_devices()] == ["d1"]
    pet._hovered = True
    pet._update_animation_interval()
    assert not pet._anim_timer.isActive()
    pet.close()


def test_settings_dialog_has_v31_controls() -> None:
    _ensure_qapp()
    dlg = SettingsDialog(AppConfig(hidden_device_ids=["x1"]))
    assert dlg._restore_hidden_btn.isEnabled()
    assert dlg._sanitize_diag_chk.isChecked()
    assert dlg._pet_rail_layout_combo.count() == 3
    dlg.close()


def test_reconcile_preserves_real_name_over_usb_receiver_fallback() -> None:
    mgr = DeviceStateManager()
    real = DeviceInfo(
        "usb:logi:slot1", "PRO X Wireless", "Logitech", DeviceCategory.MOUSE,
        ConnectionType.WIRELESS_24G, 85, BatteryStatus.DISCHARGING,
        extra={"container_key": "LOGI1"},
    )
    fallback = DeviceInfo(
        "usb:logi:slot1", "USB Receiver", "Logitech", DeviceCategory.MOUSE,
        ConnectionType.WIRELESS_24G, 85, BatteryStatus.DISCHARGING,
        extra={"container_key": "LOGI1"},
    )
    res1 = mgr.reconcile([real], present_containers={"LOGI1"}, now_monotonic=10.0)
    assert res1[0].name == "PRO X Wireless"
    res2 = mgr.reconcile([fallback], present_containers={"LOGI1"}, now_monotonic=25.0)
    assert res2[0].name == "PRO X Wireless"


def test_runtime_estimate_avoids_false_minute_precision() -> None:
    assert format_remaining_time(None) == "数据积累中"
    assert format_remaining_time(0.4) == "约 25 分钟"
    assert "小时" in format_remaining_time(1.5) and "分钟" in format_remaining_time(1.5)
    # >= 2 hours must NOT output misleading minute-level precision
    est_39 = format_remaining_time(39.67)
    assert est_39 == "约 40 小时" and "分钟" not in est_39
    assert format_remaining_time(72.0) == "约 3.0 天"


def test_history_chart_renders_states_and_sparse_span() -> None:
    _ensure_qapp()
    from src.core.history import BatterySample

    chart = BatteryHistoryChart()
    chart.resize(540, 220)
    now = time.time()
    # Sparse (< 30 min) mixed states: discharging, charging, sleeping
    chart.set_data(
        [
            BatterySample(now - 600, 100, BatteryStatus.CHARGING.value, True),
            BatterySample(now - 300, 98, BatteryStatus.DISCHARGING.value, True),
            BatterySample(now, 97, BatteryStatus.SLEEPING.value, False),
        ],
        window_hours=24,
    )
    pm = chart.grab()
    assert not pm.isNull()
    # Empty state renders cleanly
    chart.set_data([], window_hours=24 * 7)
    assert not chart.grab().isNull()


def test_info_panel_grouped_cards_and_dynamic_col_width(tmp_path: Path) -> None:
    _ensure_qapp()
    from PyQt6.QtWidgets import QTableWidget

    store = BatteryHistoryStore(path=tmp_path / "h.json", autosave=False)
    dev = DeviceInfo(
        "usb:m1", "PRO X Wireless", "Logitech", DeviceCategory.MOUSE,
        ConnectionType.WIRELESS_24G, 85, BatteryStatus.DISCHARGING,
        voltage_mv=4020, protocol="HID++ 2.0", vid=0x046D, pid=0xC547,
        extra={"firmware_version": "25.1.18"},
    )
    panel = DeviceControlPanel(AppConfig(), history_store=store)
    panel.resize(640, 720)
    panel.set_device(dev, force_reload=False)
    panel._switch_subtab(2)

    tables = panel._info_sections_host.findChildren(QTableWidget)
    assert len(tables) == 4  # 基本信息 / 连接信息 / 电池信息 / 硬件信息（高级）
    for tbl in tables:
        assert tbl.columnWidth(0) >= 124
    panel.close()


def test_battery_rail_distinguishes_wired_power_from_unknown() -> None:
    _ensure_qapp()
    from PyQt6.QtCore import QRectF
    from PyQt6.QtGui import QImage, QPainter
    from src.ui.pet_battery_rail import draw_battery_rail

    wired = DeviceInfo("w1", "Jet75-II", "MCHOSE", DeviceCategory.KEYBOARD, ConnectionType.WIRED, None, BatteryStatus.WIRED_POWER)
    unknown = DeviceInfo("u1", "BT Dev", "Sony", DeviceCategory.HEADSET, ConnectionType.BLUETOOTH, None, BatteryStatus.UNKNOWN)

    imgs = []
    for d in (wired, unknown):
        layout = compute_battery_rail_layout("right", 1, QSize(200, 200))
        img = QImage(layout.size.width(), layout.size.height(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        draw_battery_rail(p, QRectF(0, 0, layout.size.width(), layout.size.height()), [d], layout, "dark")
        p.end()
        imgs.append(img)

    # Rendered pixels for wired power ("USB" + bar) must differ from unknown ("--")
    assert imgs[0] != imgs[1]
