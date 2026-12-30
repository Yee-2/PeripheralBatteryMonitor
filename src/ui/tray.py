"""v3.2.0 Windows system tray controller with cat-ear dynamic icons, 4 display modes, and quick battery panel."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QObject, QPoint, QRect, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QActionGroup, QCursor, QGuiApplication
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from src.config import AppConfig
from src.core.status import describe_device_battery
from src.models import BatteryStatus, DeviceInfo
from src.ui.icons import (
    battery_color,
    create_app_icon,
    create_app_pixmap,
    create_tray_icon,
    draw_category_pixmap,
    render_ui_icon,
)
from src.ui.theme import get_palette


class _QuickDeviceRow(QFrame):
    """Single clickable device row inside TrayQuickPanel."""

    clicked = pyqtSignal(str)

    def __init__(self, device: DeviceInfo, display_name: str, theme: str, low_threshold: int = 20) -> None:
        super().__init__()
        self.device_id = device.device_id
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("TrayQuickRow")
        pal = get_palette(theme)
        is_dark = theme != "light"
        disp = describe_device_battery(device, low_threshold=low_threshold)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(10)

        ico = QLabel()
        ico.setFixedSize(26, 26)
        ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ico_col = battery_color(device.battery_percent, device.status) if disp.is_wired else pal["text_secondary"]
        ico.setPixmap(draw_category_pixmap(device.category, 20, ico_col))
        lay.addWidget(ico)

        mid = QVBoxLayout()
        mid.setSpacing(1)
        name_lbl = QLabel(display_name)
        name_lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {pal['text']};")
        sub_lbl = QLabel(f"{device.connection.label} · {disp.status_text}")
        sub_lbl.setStyleSheet(f"font-size: 10.5px; color: {pal['text_muted']};")
        mid.addWidget(name_lbl)
        mid.addWidget(sub_lbl)
        lay.addLayout(mid, stretch=1)

        pct_col = (
            pal["danger"]
            if disp.is_warning
            else (
                pal["text_muted"]
                if (disp.is_unknown or disp.is_offline)
                else battery_color(device.battery_percent, device.status).name()
            )
        )
        pct_lbl = QLabel(disp.short_text if not disp.is_wired else "有线")
        pct_lbl.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {pct_col};")
        lay.addWidget(pct_lbl)

        hover_bg = "rgba(91, 91, 255, 0.16)" if is_dark else "#ECECFE"
        row_bg = "rgba(255, 255, 255, 0.03)" if is_dark else "#F6F7FC"
        self.setStyleSheet(
            f"QFrame#TrayQuickRow {{ background-color: {row_bg}; border-radius: 10px; border: 1px solid {pal['border']}; }}"
            f"QFrame#TrayQuickRow:hover {{ background-color: {hover_bg}; border-color: {pal['accent']}; }}"
        )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.device_id)
        super().mousePressEvent(event)


class TrayQuickPanel(QWidget):
    """Lightweight click-outside-dismissing battery overview panel for single-click tray action."""

    device_selected = pyqtSignal(str)
    open_main_requested = pyqtSignal()
    refresh_requested = pyqtSignal()
    pet_toggle_requested = pyqtSignal(bool)
    theme_toggle_requested = pyqtSignal()

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._devices: list[DeviceInfo] = []
        self.setWindowFlags(
            Qt.WindowType.Popup
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(310)
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(6, 6, 6, 6)
        self._card = QFrame()
        self._card.setObjectName("TrayQuickCard")
        self._card_lay = QVBoxLayout(self._card)
        self._card_lay.setContentsMargins(12, 12, 12, 12)
        self._card_lay.setSpacing(8)
        self._root.addWidget(self._card)

    def update_state(self, config: AppConfig, devices: list[DeviceInfo]) -> None:
        self._config = config
        self._devices = list(devices)
        self._rebuild()

    def _rebuild(self) -> None:
        while self._card_lay.count() > 0:
            item = self._card_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

        pal = get_palette(self._config.theme)
        is_dark = self._config.theme != "light"
        card_bg = "#191C32" if is_dark else "#FFFFFF"
        card_bd = "#2E3354" if is_dark else "#DDE0EE"
        self._card.setStyleSheet(
            f"QFrame#TrayQuickCard {{ background-color: {card_bg}; border: 1px solid {card_bd}; border-radius: 14px; }}"
        )

        # Header
        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        logo = QLabel()
        logo.setPixmap(create_app_pixmap(22))
        logo.setFixedSize(22, 22)
        title = QLabel("外设电量")
        title.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {pal['text']};")
        hdr.addWidget(logo)
        hdr.addWidget(title)
        hdr.addStretch()

        cnt_lbl = QLabel(f"{len(self._devices)} 台设备")
        cnt_lbl.setStyleSheet(f"font-size: 11px; color: {pal['text_muted']};")
        hdr.addWidget(cnt_lbl)
        self._card_lay.addLayout(hdr)

        # Device list
        if not self._devices:
            empty = QLabel("暂未检测到外设设备")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet(f"color: {pal['text_muted']}; font-size: 12px; padding: 18px 0;")
            self._card_lay.addWidget(empty)
        else:
            for dev in self._devices[:6]:
                name = self._config.custom_names.get(dev.device_id, dev.name)
                thresh = int(self._config.device_low_thresholds.get(dev.device_id, self._config.low_battery_threshold))
                row = _QuickDeviceRow(dev, name, self._config.theme, low_threshold=thresh)
                row.clicked.connect(self._on_device_clicked)
                self._card_lay.addWidget(row)

        # Footer quick actions
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {pal['border']}; background-color: {pal['border']}; max-height: 1px;")
        self._card_lay.addWidget(sep)

        foot = QHBoxLayout()
        foot.setSpacing(6)
        btn_style = (
            f"QPushButton {{ background: transparent; border: 1px solid {pal['border']}; border-radius: 8px; "
            f"color: {pal['text_secondary']}; font-size: 11.5px; font-weight: 600; padding: 5px 8px; }}"
            f"QPushButton:hover {{ border-color: {pal['accent']}; color: {pal['accent']}; }}"
        )
        pri_style = (
            f"QPushButton {{ background-color: {pal['accent_solid']}; border: none; border-radius: 8px; "
            "color: #FFFFFF; font-size: 11.5px; font-weight: 600; padding: 5px 10px; }"
            f"QPushButton:hover {{ background-color: {pal['accent']}; }}"
        )

        ref_btn = QPushButton("刷新")
        ref_btn.setIcon(render_ui_icon("refresh", 13, pal["text_secondary"]))
        ref_btn.setIconSize(QSize(13, 13))
        ref_btn.setStyleSheet(btn_style)
        ref_btn.clicked.connect(self.refresh_requested.emit)

        pet_btn = QPushButton("桌宠")
        pet_btn.setIcon(render_ui_icon("pet", 13, pal["accent"] if self._config.floating_pet_enabled else pal["text_secondary"]))
        pet_btn.setIconSize(QSize(13, 13))
        pet_btn.setStyleSheet(btn_style)
        pet_btn.clicked.connect(lambda: (self.pet_toggle_requested.emit(not self._config.floating_pet_enabled), self.hide()))

        open_btn = QPushButton("打开主界面")
        open_btn.setStyleSheet(pri_style)
        open_btn.clicked.connect(lambda: (self.hide(), self.open_main_requested.emit()))

        foot.addWidget(ref_btn)
        foot.addWidget(pet_btn)
        foot.addStretch()
        foot.addWidget(open_btn)
        self._card_lay.addLayout(foot)
        self.adjustSize()

    @staticmethod
    def _clear_layout(lay) -> None:
        while lay.count() > 0:
            it = lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def _on_device_clicked(self, device_id: str) -> None:
        self.hide()
        self.device_selected.emit(device_id)

    def show_near_tray(self, anchor_rect: Optional[QRect] = None) -> None:
        self._rebuild()
        pos = anchor_rect.center() if (anchor_rect is not None and not anchor_rect.isNull()) else QCursor.pos()
        screen = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        sz = self.sizeHint()
        x = max(avail.left() + 8, min(avail.right() - sz.width() - 8, pos.x() - sz.width() // 2))
        y = max(avail.top() + 8, min(avail.bottom() - sz.height() - 8, avail.bottom() - sz.height() - 10))
        self.move(QPoint(x, y))
        self.show()
        self.raise_()


class TrayController(QObject):
    """Manages QSystemTrayIcon, 4 dynamic modes, quick popup panel, context menu, and alerts."""

    toggle_window_requested = pyqtSignal()
    show_window_requested = pyqtSignal()
    device_selected = pyqtSignal(str)
    refresh_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    auto_start_toggled = pyqtSignal(bool)
    floating_pet_toggled = pyqtSignal(bool)
    theme_toggle_requested = pyqtSignal()
    tray_display_mode_changed = pyqtSignal(str)
    pin_device_requested = pyqtSignal(str)
    quit_requested = pyqtSignal()

    def __init__(self, config: AppConfig, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._devices: list[DeviceInfo] = []
        self._tray = QSystemTrayIcon(create_app_icon(), self)
        self._tray.setToolTip("外设电量监控 · 正在扫描...")
        self._tray.activated.connect(self._on_activated)

        self._quick_panel = TrayQuickPanel(config)
        self._quick_panel.device_selected.connect(self.device_selected.emit)
        self._quick_panel.open_main_requested.connect(self.show_window_requested.emit)
        self._quick_panel.refresh_requested.connect(self.refresh_requested.emit)
        self._quick_panel.pet_toggle_requested.connect(self.floating_pet_toggled.emit)
        self._quick_panel.theme_toggle_requested.connect(self.theme_toggle_requested.emit)

        self._single_click_timer = QTimer(self)
        self._single_click_timer.setSingleShot(True)
        self._single_click_timer.setInterval(210)
        self._single_click_timer.timeout.connect(self._toggle_quick_panel)

        self._menu = QMenu()
        self._tray.setContextMenu(self._menu)
        self._refresh_visuals()

    def show(self) -> None:
        self._tray.show()

    def hide(self) -> None:
        self._quick_panel.hide()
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
        if self._config.tray_mode == "pinned" and self._config.pinned_device_id:
            pinned = next(
                (d for d in self._devices if d.device_id == self._config.pinned_device_id),
                None,
            )
            if pinned is not None:
                return pinned

        if with_bat:
            online_bat = [d for d in with_bat if d.is_online]
            pool = online_bat or with_bat
            return min(pool, key=lambda d: d.battery_percent if d.battery_percent is not None else 999)
        return self._devices[0] if self._devices else None

    def _refresh_visuals(self) -> None:
        mode = getattr(self._config, "tray_display_mode", "smart") or "smart"
        target = self._select_tray_target()
        if mode == "brand":
            self._tray.setIcon(create_app_icon())
        elif target is not None:
            self._tray.setIcon(
                create_tray_icon(
                    target.battery_percent,
                    target.status,
                    display_mode=mode,
                    category=target.category,
                    is_online=target.is_online,
                )
            )
        else:
            self._tray.setIcon(
                create_tray_icon(
                    None,
                    BatteryStatus.UNKNOWN,
                    display_mode=mode,
                    is_online=True,
                )
            )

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
        self._quick_panel.update_state(self._config, self._devices)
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

        # Tray display mode submenu
        mode_menu = self._menu.addMenu(render_ui_icon("sliders", 14, ic), "托盘图标模式")
        mode_group = QActionGroup(mode_menu)
        mode_group.setExclusive(True)
        cur_mode = getattr(self._config, "tray_display_mode", "smart") or "smart"
        for m_label, m_key in (
            ("智能模式（猫耳动态状态）", "smart"),
            ("纯数字模式（85 / 60 / 20）", "numeric"),
            ("设备模式（鼠标/耳机/键盘）", "device"),
            ("品牌模式（新版猫耳图标）", "brand"),
        ):
            m_act = QAction(m_label, mode_menu)
            m_act.setCheckable(True)
            m_act.setChecked(cur_mode == m_key)
            m_act.triggered.connect(lambda _chk, k=m_key: self.tray_display_mode_changed.emit(k))
            mode_group.addAction(m_act)
            mode_menu.addAction(m_act)

        theme_lbl = "切换为深色主题" if self._config.theme == "light" else "切换为浅色主题"
        theme_ico = "theme_dark" if self._config.theme == "light" else "theme_light"
        theme_act = QAction(render_ui_icon(theme_ico, 14, ic), theme_lbl, self._menu)
        theme_act.triggered.connect(self.theme_toggle_requested.emit)
        self._menu.addAction(theme_act)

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

    def _toggle_quick_panel(self) -> None:
        if self._quick_panel.isVisible():
            self._quick_panel.hide()
            return
        self._quick_panel.show_near_tray(self._tray.geometry())

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._single_click_timer.stop()
            self._quick_panel.hide()
            self.show_window_requested.emit()
        elif reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._single_click_timer.start()

    def show_minimized_hint(self) -> None:
        if self._tray.supportsMessages():
            self._tray.showMessage(
                "外设电量监控",
                "程序已最小化到系统托盘：单击查看快捷电量面板，双击打开主界面。",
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
