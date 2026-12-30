"""Windows system tray controller with dynamic battery icon, vector menu icons, and toast alerts."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

from src.config import AppConfig
from src.core.status import describe_device_battery
from src.models import BatteryStatus, DeviceInfo
from src.ui.icons import create_app_icon, create_tray_icon, render_ui_icon
from src.ui.theme import get_palette


class TrayController(QObject):
    """Manages QSystemTrayIcon, live device menu, dynamic icon, and low-battery alerts."""

    toggle_window_requested = pyqtSignal()
    show_window_requested = pyqtSignal()
    refresh_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    auto_start_toggled = pyqtSignal(bool)
    floating_pet_toggled = pyqtSignal(bool)
    pin_device_requested = pyqtSignal(str)
    quit_requested = pyqtSignal()

    def __init__(self, config: AppConfig, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._devices: list[DeviceInfo] = []
        self._tray = QSystemTrayIcon(create_app_icon(), self)
        self._tray.setToolTip("外设电量监控 · 正在扫描...")
        self._tray.activated.connect(self._on_activated)

        self._menu = QMenu()
        self._tray.setContextMenu(self._menu)
        self._rebuild_menu()

    def show(self) -> None:
        self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def update_config(self, config: AppConfig) -> None:
        self._config = config
        self._refresh_visuals()

    def update_devices(self, devices: list[DeviceInfo]) -> None:
        self._devices = list(devices)
        self._refresh_visuals()

    def _display_name(self, dev: DeviceInfo) -> str:
        return self._config.custom_names.get(dev.device_id, dev.name)

    def _select_tray_target(self) -> Optional[DeviceInfo]:
        with_bat = [d for d in self._devices if d.battery_percent is not None]
        if not with_bat:
            return None

        if self._config.tray_mode == "pinned" and self._config.pinned_device_id:
            pinned = next(
                (d for d in with_bat if d.device_id == self._config.pinned_device_id),
                None,
            )
            if pinned is not None:
                return pinned

        online_bat = [d for d in with_bat if d.is_online]
        pool = online_bat or with_bat
        return min(pool, key=lambda d: d.battery_percent if d.battery_percent is not None else 999)

    def _refresh_visuals(self) -> None:
        target = self._select_tray_target()
        if target is not None:
            self._tray.setIcon(create_tray_icon(target.battery_percent, target.status))
        else:
            self._tray.setIcon(create_app_icon())

        if not self._devices:
            tip = "外设电量监控\n未检测到外设"
        else:
            lines: list[str] = []
            for d in self._devices[:5]:
                name = self._display_name(d)
                if len(name) > 18:
                    name = name[:16] + ".."
                disp = describe_device_battery(d, low_threshold=self._config.low_battery_threshold)
                if disp.is_charging:
                    lines.append(f"{name}: {disp.short_text}⚡ ({d.connection.label})")
                elif disp.is_sleeping:
                    lines.append(f"{name}: {disp.short_text} (休眠)")
                elif disp.is_offline:
                    lines.append(f"{name}: 离线")
                elif disp.is_wired:
                    lines.append(f"{name}: 有线供电")
                elif disp.is_unknown:
                    lines.append(f"{name}: 电量未知 ({d.connection.label})")
                else:
                    lines.append(f"{name}: {disp.short_text} ({d.connection.label})")
            tip = "\n".join(lines)
            if len(tip) > 125:
                tip = tip[:122] + "..."
        self._tray.setToolTip(tip)
        self._rebuild_menu()

    def _rebuild_menu(self) -> None:
        self._menu.clear()
        pal = get_palette(self._config.theme)
        ic = pal["text_secondary"]

        if self._devices:
            for dev in self._devices:
                name = self._display_name(dev)
                disp = describe_device_battery(dev, low_threshold=self._config.low_battery_threshold)
                if disp.show_pin and dev.battery_percent is not None:
                    label = f"{dev.category.label} · {name}  —  {disp.primary_text} ({disp.status_text})"
                    act = QAction(label, self._menu)
                    act.setCheckable(True)
                    act.setChecked(
                        self._config.tray_mode == "pinned"
                        and self._config.pinned_device_id == dev.device_id
                    )
                    act.triggered.connect(
                        lambda _chk, did=dev.device_id: self.pin_device_requested.emit(did)
                    )
                    self._menu.addAction(act)
                else:
                    act = QAction(
                        f"{dev.category.label} · {name}  —  {disp.status_text}",
                        self._menu,
                    )
                    act.setEnabled(False)
                    self._menu.addAction(act)
            self._menu.addSeparator()
        else:
            empty_act = QAction("暂未检测到外设设备", self._menu)
            empty_act.setEnabled(False)
            self._menu.addAction(empty_act)
            self._menu.addSeparator()

        show_act = QAction(render_ui_icon("open_window", 14, ic), "显示主窗口", self._menu)
        show_act.triggered.connect(self.show_window_requested.emit)
        self._menu.addAction(show_act)

        refresh_act = QAction(render_ui_icon("refresh", 14, ic), "立即刷新电量", self._menu)
        refresh_act.triggered.connect(self.refresh_requested.emit)
        self._menu.addAction(refresh_act)

        pet_label = "关闭桌宠" if self._config.floating_pet_enabled else "开启桌宠"
        pet_act = QAction(render_ui_icon("pet", 14, ic), pet_label, self._menu)
        pet_act.setCheckable(True)
        pet_act.setChecked(self._config.floating_pet_enabled)
        pet_act.triggered.connect(self.floating_pet_toggled.emit)
        self._menu.addAction(pet_act)

        auto_act = QAction("开机自启动", self._menu)
        auto_act.setCheckable(True)
        auto_act.setChecked(self._config.auto_start)
        auto_act.triggered.connect(self.auto_start_toggled.emit)
        self._menu.addAction(auto_act)

        settings_act = QAction(render_ui_icon("settings", 14, ic), "设置与诊断...", self._menu)
        settings_act.triggered.connect(self.settings_requested.emit)
        self._menu.addAction(settings_act)

        self._menu.addSeparator()

        quit_act = QAction(render_ui_icon("close", 14, ic), "退出程序", self._menu)
        quit_act.triggered.connect(self.quit_requested.emit)
        self._menu.addAction(quit_act)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_window_requested.emit()

    def show_minimized_hint(self) -> None:
        if self._tray.supportsMessages():
            self._tray.showMessage(
                "外设电量监控",
                "程序已隐藏到系统托盘后台实时监控，点击托盘图标可随时打开。",
                QSystemTrayIcon.MessageIcon.Information,
                2500,
            )

    def show_low_battery_alerts(self, devices: list[DeviceInfo]) -> None:
        if not devices or not self._tray.supportsMessages():
            return
        lines = [
            f"{self._display_name(d)} ({d.category.label}) 剩余 {d.battery_percent}%"
            for d in devices
        ]
        self._tray.showMessage(
            "外设低电量提醒",
            "\n".join(lines) + "\n请及时充电以防断联。",
            QSystemTrayIcon.MessageIcon.Warning,
            5000,
        )

    def show_smart_alerts(self, alerts: list) -> None:
        if not alerts or not self._tray.supportsMessages():
            return
        first = alerts[0]
        title = getattr(first, "title", "外设状态提醒")
        if len(alerts) == 1:
            dev_name = self._display_name(first.device) if hasattr(first, "device") else ""
            raw_msg = getattr(first, "message", "")
            msg = raw_msg.replace(first.device.name, dev_name, 1) if dev_name else raw_msg
        else:
            msg = "\n".join(getattr(a, "message", "") for a in alerts[:4])
        self._tray.showMessage(
            title,
            msg,
            QSystemTrayIcon.MessageIcon.Information,
            4000,
        )
