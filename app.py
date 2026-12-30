"""Application entry point for Peripheral Battery Monitor."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import threading
import traceback
from pathlib import Path
from typing import Any, Optional

from PyQt6.QtCore import QObject, QThread, pyqtSignal
from PyQt6.QtWidgets import QApplication, QMessageBox

from src.config import AppConfig, get_log_path, load_config, save_config, set_auto_start
from src.controls.models import ControlResult
from src.core.history import BatteryHistoryStore
from src.core.hotplug import WinDeviceChangeFilter
from src.core.monitor import DeviceMonitorWorker
from src.models import DeviceInfo
from src.single_instance import SingleInstanceGuard
from src.ui.floating_pet import FloatingPetWidget
from src.ui.icons import create_app_icon
from src.ui.main_window import MainWindow
from src.ui.theme import get_stylesheet
from src.ui.tray import TrayController


def _setup_logging() -> logging.Logger:
    log_path = get_log_path()
    logger = logging.getLogger("PeripheralBatteryMonitor")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        )
        logger.addHandler(handler)
    return logger


def _install_exception_hooks(logger: logging.Logger) -> None:
    def _excepthook(exc_type, exc_value, exc_tb) -> None:
        msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logger.error("Unhandled exception:\n%s", msg)
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    def _thread_excepthook(args) -> None:
        msg = "".join(
            traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)
        )
        logger.error("Unhandled thread exception:\n%s", msg)

    sys.excepthook = _excepthook
    threading.excepthook = _thread_excepthook


class AppController(QObject):
    """Coordinates MainWindow, FloatingPet, TrayController, SettingsDialog, MonitorWorker, and ControlWorker."""

    request_refresh = pyqtSignal()
    request_stop = pyqtSignal()
    request_config_update = pyqtSignal(object)
    request_control_config_update = pyqtSignal(object)
    request_diagnostics = pyqtSignal()
    request_load_params = pyqtSignal(object)
    request_apply_param = pyqtSignal(object, str, object)
    request_apply_params_batch = pyqtSignal(object, object)
    _control_load_params = pyqtSignal(object)
    _control_apply_param = pyqtSignal(object, str, object)
    _control_apply_params_batch = pyqtSignal(object, object)
    _control_config_update = pyqtSignal(object)

    def __init__(self, app: QApplication, start_minimized: bool, logger: logging.Logger) -> None:
        super().__init__()
        self.app = app
        self.logger = logger
        self.config = load_config()
        self.app.setStyleSheet(get_stylesheet(self.config.theme))
        self.history_store = BatteryHistoryStore()

        self.guard = SingleInstanceGuard(self)
        self.window = MainWindow(self.config, history_store=self.history_store)
        self.tray = TrayController(self.config)
        self.floating_pet = FloatingPetWidget(self.config)
        self._active_settings_dialog: Optional[Any] = None
        self._pending_device_params: Optional[DeviceInfo] = None
        self._pending_threshold_results: dict[str, ControlResult] = {}

        self.worker_thread = QThread()
        self.worker = DeviceMonitorWorker(self.config, history_store=self.history_store)
        self.worker.moveToThread(self.worker_thread)

        self.control_thread: Optional[QThread] = None
        self.control_worker: Optional[Any] = None

        self._hotplug_filter = WinDeviceChangeFilter(self.request_refresh.emit)
        self._connect_signals()

        self._start_minimized = start_minimized or self.config.start_minimized

    def _connect_signals(self) -> None:
        self.worker_thread.started.connect(self.worker.start)
        self.request_refresh.connect(self.worker.refresh_now)
        self.request_stop.connect(self.worker.stop)
        self.request_config_update.connect(self.worker.update_config)
        self.request_diagnostics.connect(self.worker.collect_diagnostics)

        self.worker.scan_started.connect(lambda: self.window.set_scanning(True))
        self.worker.devices_updated.connect(self._on_devices_updated)
        self.worker.low_battery_alerts.connect(self.tray.show_low_battery_alerts)
        self.worker.smart_alerts.connect(self.tray.show_smart_alerts)
        self.worker.diagnostics_ready.connect(self._on_diagnostics_ready)
        self.worker.scan_error.connect(self._on_scan_error)

        self.request_control_config_update.connect(self._on_control_config_update)
        self.request_load_params.connect(self._on_request_load_params)
        self.request_apply_param.connect(self._on_request_apply_param)
        self.request_apply_params_batch.connect(self._on_request_apply_params_batch)

        self.window.refresh_requested.connect(self.request_refresh.emit)
        self.window.settings_requested.connect(self.open_settings)
        self.window.floating_pet_toggled.connect(self._on_floating_pet_toggled)
        self.window.theme_toggle_requested.connect(self._on_theme_toggle)
        self.window.pin_toggled.connect(self._on_pin_toggled)
        self.window.favorite_toggled.connect(self._on_favorite_toggled)
        self.window.hide_device_requested.connect(self._on_hide_device)
        self.window.move_device_requested.connect(self._on_move_device)
        self.window.rename_device_requested.connect(self._on_rename_device)
        self.window.reset_device_name_requested.connect(self._on_reset_name)
        self.window.change_icon_requested.connect(self._on_change_icon)
        self.window.reset_icon_requested.connect(self._on_reset_icon)
        self.window.device_threshold_changed.connect(self._on_device_threshold_changed)
        self.window.reload_params_requested.connect(self._on_panel_reload_requested)
        self.window.window_shown.connect(self._load_deferred_device_params)
        self.window.window_visibility_changed.connect(self.worker.set_window_visible)
        self.window.param_apply_requested.connect(self.request_apply_param.emit)
        self.window.params_save_requested.connect(self._on_params_save_requested)
        self.window.minimized_to_tray.connect(self.tray.show_minimized_hint)

        self.floating_pet.device_selected.connect(self.window.select_device_and_show)
        self.floating_pet.open_main_requested.connect(self.window.show_and_activate)
        self.floating_pet.refresh_requested.connect(self.request_refresh.emit)
        self.floating_pet.close_requested.connect(lambda: self._on_floating_pet_toggled(False))
        self.floating_pet.config_changed.connect(self._apply_config)

        self.tray.toggle_window_requested.connect(self.window.toggle_visibility)
        self.tray.show_window_requested.connect(self.window.show_and_activate)
        self.tray.device_selected.connect(self.window.select_device_and_show)
        self.tray.refresh_requested.connect(self.request_refresh.emit)
        self.tray.settings_requested.connect(self.open_settings)
        self.tray.floating_pet_toggled.connect(self._on_floating_pet_toggled)
        self.tray.theme_toggle_requested.connect(self._on_theme_toggle)
        self.tray.tray_display_mode_changed.connect(self._on_tray_display_mode_changed)
        self.tray.auto_start_toggled.connect(self._on_auto_start_toggled)
        self.tray.pin_device_requested.connect(self._on_tray_pin_clicked)
        self.tray.quit_requested.connect(self._request_quit)

        self.guard.show_requested.connect(self.window.show_and_activate)

    def _ensure_control_worker(self) -> None:
        if self.control_worker is not None:
            return

        from src.controls.controller import ControlWorker

        thread = QThread(self)
        worker = ControlWorker(self.config)
        worker.moveToThread(thread)
        thread.finished.connect(worker.deleteLater)

        self._control_load_params.connect(worker.load_params)
        self._control_apply_param.connect(worker.apply_param)
        self._control_apply_params_batch.connect(worker.apply_params_batch)
        self._control_config_update.connect(worker.update_config)
        worker.params_loaded.connect(self.window.set_device_params)
        worker.param_applied.connect(self._on_param_applied)
        worker.params_batch_applied.connect(self._on_params_batch_applied)

        self.control_thread = thread
        self.control_worker = worker
        thread.start()

    def _on_request_load_params(self, device: DeviceInfo) -> None:
        self._ensure_control_worker()
        self._control_load_params.emit(device)

    def _on_request_apply_param(self, device: DeviceInfo, key: str, value: Any) -> None:
        self._ensure_control_worker()
        self._control_apply_param.emit(device, key, value)

    def _on_request_apply_params_batch(self, device: DeviceInfo, changes: dict) -> None:
        self._ensure_control_worker()
        self._control_apply_params_batch.emit(device, changes)

    def _on_control_config_update(self, config: AppConfig) -> None:
        if self.control_worker is not None:
            self._control_config_update.emit(config)

    def _on_panel_reload_requested(self, device: DeviceInfo) -> None:
        if not self.window.isVisible():
            self._pending_device_params = device
            return
        self.request_load_params.emit(device)

    def _load_deferred_device_params(self) -> None:
        device = self._pending_device_params
        self._pending_device_params = None
        if device is not None:
            self.request_load_params.emit(device)

    def start(self) -> bool:
        if not self.guard.acquire():
            return False

        self.app.installNativeEventFilter(self._hotplug_filter)
        self.tray.show()
        self.worker_thread.start()

        self.floating_pet.set_enabled(self.config.floating_pet_enabled)

        if self._start_minimized:
            self.window.hide()
        else:
            self.window.show_and_activate()
        return True

    def _on_devices_updated(self, devices, updated_at) -> None:
        self.window.update_devices(devices, updated_at)
        self.tray.update_devices(devices)
        self.floating_pet.update_devices(devices)

    def _on_scan_error(self, err: str) -> None:
        self.window.set_scanning(False)
        self.logger.warning("Scan error: %s", err)

    def _on_param_applied(self, _device_id: str, result: ControlResult) -> None:
        self.window.show_control_result(result)

    def _on_params_save_requested(self, device, changes: dict[str, Any]) -> None:
        if not changes:
            return
        pending = dict(changes)
        if "device_low_threshold" in pending:
            thresh = int(pending.pop("device_low_threshold"))
            if thresh <= 0:
                self.config.device_low_thresholds.pop(device.device_id, None)
            else:
                self.config.device_low_thresholds[device.device_id] = thresh
            self._apply_config(self.config)
            self._pending_threshold_results[device.device_id] = ControlResult(
                True,
                "device_low_threshold",
                thresh,
                "已更新单设备低电量阈值",
            )

        if pending:
            self.request_apply_params_batch.emit(device, pending)
        else:
            thresh_res = self._pending_threshold_results.pop(device.device_id, None)
            results = [thresh_res] if thresh_res else []
            self.window.on_params_batch_applied(device.device_id, results)
            if thresh_res:
                self.window.show_toast(thresh_res.message, ok=True)

    def _on_params_batch_applied(self, device_id: str, results: list[ControlResult]) -> None:
        all_results = list(results)
        thresh_res = self._pending_threshold_results.pop(device_id, None)
        if thresh_res is not None:
            all_results.append(thresh_res)

        cache_updated = False
        dev_cache = self.config.saved_param_cache.setdefault(device_id, {})
        for res in results:
            if res.ok:
                dev_cache[res.key] = res.value
                cache_updated = True
        if cache_updated:
            save_config(self.config)
            self.request_control_config_update.emit(self.config)

        self.window.on_params_batch_applied(device_id, all_results)

        ok_cnt = sum(1 for r in all_results if r.ok)
        fail_items = [r for r in all_results if not r.ok]
        if not fail_items:
            self.window.show_toast(f"已保存并应用 {ok_cnt} 项设置", ok=True)
        elif ok_cnt == 0:
            self.window.show_toast(f"保存失败：{fail_items[0].message}", ok=False)
        else:
            self.window.show_toast(
                f"已保存 {ok_cnt} 项，{len(fail_items)} 项失败：{fail_items[0].message}",
                ok=False,
            )

    def _on_floating_pet_toggled(self, enabled: bool) -> None:
        self.config.floating_pet_enabled = bool(enabled)
        self._apply_config(self.config)
        self.window.show_toast(
            "已开启桌宠" if enabled else "已关闭桌宠",
            ok=True,
        )

    def _on_theme_toggle(self) -> None:
        self.config.theme = "light" if self.config.theme == "dark" else "dark"
        self._apply_config(self.config)
        self.window.show_toast(
            "已切换为浅色主题" if self.config.theme == "light" else "已切换为深色主题",
            ok=True,
        )

    def _on_tray_display_mode_changed(self, mode: str) -> None:
        self.config.tray_display_mode = mode
        self._apply_config(self.config)
        label_map = {
            "smart": "智能模式",
            "numeric": "纯数字模式",
            "device": "设备图标模式",
            "brand": "品牌图标模式",
        }
        self.window.show_toast(f"托盘图标已切换为：{label_map.get(mode, mode)}", ok=True)

    def _on_pin_toggled(self, device_id: str, checked: bool) -> None:
        if checked:
            self.config.tray_mode = "pinned"
            self.config.pinned_device_id = device_id
            self.window.show_toast("已将该设备固定到系统托盘图标", ok=True)
        else:
            if self.config.pinned_device_id == device_id:
                self.config.tray_mode = "lowest"
                self.config.pinned_device_id = ""
                self.window.show_toast("已恢复自动显示最低电量设备", ok=True)
        self._apply_config(self.config)

    def _on_favorite_toggled(self, device_id: str, checked: bool) -> None:
        favs = list(self.config.favorite_device_ids)
        if checked and device_id not in favs:
            favs.insert(0, device_id)
            self.window.show_toast("已置顶到设备列表顶部", ok=True)
        elif not checked and device_id in favs:
            favs.remove(device_id)
            self.window.show_toast("已取消列表置顶", ok=True)
        self.config.favorite_device_ids = favs
        self._apply_config(self.config)

    def _on_hide_device(self, device_id: str) -> None:
        if device_id not in self.config.hidden_device_ids:
            self.config.hidden_device_ids.append(device_id)
            self._apply_config(self.config)
            self.window.show_toast("已隐藏设备（可在设置中恢复显示）", ok=True)

    def _on_move_device(self, device_id: str, delta: int) -> None:
        current_ids = [d.device_id for d in self.window._visible_devices()]
        if device_id not in current_ids:
            return
        idx = current_ids.index(device_id)
        new_idx = max(0, min(len(current_ids) - 1, idx + int(delta)))
        if new_idx == idx:
            return
        current_ids.pop(idx)
        current_ids.insert(new_idx, device_id)
        self.config.device_order = current_ids
        self._apply_config(self.config)

    def _on_tray_pin_clicked(self, device_id: str) -> None:
        currently_pinned = (
            self.config.tray_mode == "pinned"
            and self.config.pinned_device_id == device_id
        )
        self._on_pin_toggled(device_id, not currently_pinned)

    def _on_rename_device(self, device_id: str, new_name: str) -> None:
        self.config.custom_names[device_id] = new_name
        self._apply_config(self.config)
        self.window.show_toast(f"设备已重命名为：{new_name}", ok=True)

    def _on_reset_name(self, device_id: str) -> None:
        if device_id in self.config.custom_names:
            del self.config.custom_names[device_id]
            self._apply_config(self.config)
            self.window.show_toast("已恢复默认设备名称", ok=True)

    def _on_change_icon(self, device_id: str, file_path: str) -> None:
        self.config.custom_icons[device_id] = file_path
        self._apply_config(self.config)
        self.window.show_toast("已更换设备自定义图标", ok=True)

    def _on_reset_icon(self, device_id: str) -> None:
        if device_id in self.config.custom_icons:
            del self.config.custom_icons[device_id]
            self._apply_config(self.config)
            self.window.show_toast("已恢复默认品牌图标", ok=True)

    def _on_device_threshold_changed(self, device_id: str, threshold: int) -> None:
        if threshold <= 0:
            self.config.device_low_thresholds.pop(device_id, None)
            self.window.show_toast("已恢复跟随全局低电量阈值", ok=True)
        else:
            self.config.device_low_thresholds[device_id] = threshold
            self.window.show_toast(f"单设备低电量提醒阈值已设为 {threshold}%", ok=True)
        self._apply_config(self.config)

    def _on_auto_start_toggled(self, enabled: bool) -> None:
        ok, err_or_cmd = set_auto_start(enabled)
        if not ok:
            QMessageBox.warning(
                self.window,
                "设置失败",
                f"无法修改 Windows 开机自启注册表项：\n{err_or_cmd}",
            )
            self.tray.update_config(self.config)
            return
        self.config.auto_start = enabled
        self._apply_config(self.config)

    def open_settings(self) -> None:
        from src.ui.settings_dialog import SettingsDialog

        dlg = SettingsDialog(self.config, parent=self.window if self.window.isVisible() else None)
        self._active_settings_dialog = dlg
        dlg.config_saved.connect(self._on_settings_saved)
        dlg.diagnostics_requested.connect(self.request_diagnostics.emit)
        try:
            dlg.exec()
        finally:
            self._active_settings_dialog = None
            dlg.deleteLater()

    def _on_diagnostics_ready(self, payload: dict) -> None:
        if self._active_settings_dialog is not None:
            self._active_settings_dialog.set_diagnostics(payload)

    def _on_settings_saved(self, new_cfg: AppConfig) -> None:
        if new_cfg.auto_start != self.config.auto_start:
            ok, msg = set_auto_start(new_cfg.auto_start)
            if not ok:
                QMessageBox.warning(
                    self.window,
                    "开机自启设置失败",
                    f"写入注册表失败：{msg}",
                )
                new_cfg.auto_start = self.config.auto_start
        self._apply_config(new_cfg)
        self.window.show_toast("设置已保存并立即生效", ok=True)

    def _apply_config(self, cfg: AppConfig) -> None:
        self.config = cfg
        save_config(cfg)
        self.app.setStyleSheet(get_stylesheet(cfg.theme))
        self.window.update_config(cfg)
        self.tray.update_config(cfg)
        self.floating_pet.update_config(cfg)
        self.request_config_update.emit(cfg)
        self.request_control_config_update.emit(cfg)

    def _request_quit(self) -> None:
        if self.window.has_unsaved_changes():
            self.window.show_and_activate()
            self.window.confirm_unsaved_before(self.shutdown)
            return
        self.shutdown()

    def shutdown(self) -> None:
        self.window.prepare_force_quit()
        self.floating_pet.close()
        self.app.removeNativeEventFilter(self._hotplug_filter)
        self.request_stop.emit()
        self.worker_thread.quit()
        self.worker_thread.wait(3000)
        if self.control_thread is not None:
            self.control_thread.quit()
            self.control_thread.wait(2000)
        self.tray.hide()
        self.guard.release()
        self.app.quit()


def run_probe(probe_file: Optional[str]) -> int:
    cfg = load_config()
    worker = DeviceMonitorWorker(cfg)
    devices = worker.scan_once_sync()
    payload = {
        "device_count": len(devices),
        "devices": [d.to_dict() for d in devices],
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if probe_file:
        out_path = Path(probe_file)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    else:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print(text)
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Windows 外设实时电量监控程序")
    parser.add_argument("--minimized", action="store_true", help="启动后静默最小化到系统托盘")
    parser.add_argument("--probe", action="store_true", help="命令行探测并输出当前识别到的设备 JSON")
    parser.add_argument("--probe-file", type=str, default=None, help="探测并写入设备 JSON 到指定文件")
    args = parser.parse_args(argv)

    logger = _setup_logging()
    _install_exception_hooks(logger)

    if args.probe or args.probe_file:
        return run_probe(args.probe_file)

    app = QApplication(sys.argv)
    app.setApplicationName("PeripheralBatteryMonitor")
    app.setWindowIcon(create_app_icon())
    app.setQuitOnLastWindowClosed(False)

    controller = AppController(app, start_minimized=args.minimized, logger=logger)
    if not controller.start():
        return 0

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
