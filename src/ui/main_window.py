"""Dual-pane interactive peripheral battery monitor & control dashboard."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QCloseEvent, QResizeEvent
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from src.config import AppConfig
from src.controls.models import ControlResult, DeviceParam
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo
from src.ui.control_panel import DeviceControlPanel
from src.ui.device_card import DeviceCard
from src.ui.icons import create_app_icon, create_app_pixmap
from src.ui.widgets_animated import AnimatedToast, LivePulseDot


class MainWindow(QMainWindow):
    """Main dual-pane dashboard window with live battery monitoring and parameter controls."""

    refresh_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    pin_toggled = pyqtSignal(str, bool)
    rename_device_requested = pyqtSignal(str, str)
    reset_device_name_requested = pyqtSignal(str)
    change_icon_requested = pyqtSignal(str, str)  # (device_id, file_path)
    reset_icon_requested = pyqtSignal(str)
    device_threshold_changed = pyqtSignal(str, int)
    param_apply_requested = pyqtSignal(object, str, object)  # (DeviceInfo, key, value)
    reload_params_requested = pyqtSignal(object)  # DeviceInfo
    minimized_to_tray = pyqtSignal()

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._devices: list[DeviceInfo] = []
        self._cards: dict[str, DeviceCard] = {}
        self._known_ids: set[str] = set()
        self._selected_id: Optional[str] = None
        self._active_filter: Optional[DeviceCategory] = None
        self._force_quit = False
        self._shown_tray_hint = False
        self._is_scanning = False

        self.setWindowTitle("外设电量监控 · Peripheral Battery Monitor")
        self.setWindowIcon(create_app_icon())
        self.resize(1000, 690)
        self.setMinimumSize(820, 560)

        self._build_ui()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Top Hero Bar
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(18, 12, 18, 12)
        top_layout.setSpacing(12)

        logo = QLabel()
        logo.setPixmap(create_app_pixmap(34))
        logo.setFixedSize(34, 34)
        top_layout.addWidget(logo)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_row = QHBoxLayout()
        title_row.setSpacing(7)
        title_lbl = QLabel("外设电量监控")
        title_lbl.setObjectName("AppTitle")
        self._pulse_dot = LivePulseDot(11)
        self._pulse_dot.setToolTip("实时后台监控运行中")
        title_row.addWidget(title_lbl)
        title_row.addWidget(self._pulse_dot)
        title_row.addStretch()
        title_col.addLayout(title_row)

        self._subtitle_lbl = QLabel("正在扫描已连接的蓝牙 / 2.4G / 有线外设...")
        self._subtitle_lbl.setObjectName("SubtitleLabel")
        title_col.addWidget(self._subtitle_lbl)
        top_layout.addLayout(title_col, stretch=1)

        # Overview summary pill
        self._summary_pill = QFrame()
        self._summary_pill.setObjectName("SummaryPill")
        sp_layout = QHBoxLayout(self._summary_pill)
        sp_layout.setContentsMargins(12, 6, 12, 6)
        sp_layout.setSpacing(14)
        self._sum_count_lbl = QLabel("设备: 0")
        self._sum_lowest_lbl = QLabel("最低电量: --")
        self._sum_charge_lbl = QLabel("充电中: 0")
        for lbl in (self._sum_count_lbl, self._sum_lowest_lbl, self._sum_charge_lbl):
            lbl.setStyleSheet("font-size: 11.5px; font-weight: 600; color: #CBD5E1;")
            sp_layout.addWidget(lbl)
        top_layout.addWidget(self._summary_pill)

        self._refresh_btn = QPushButton("↻ 立即刷新")
        self._refresh_btn.setObjectName("PrimaryButton")
        self._refresh_btn.clicked.connect(self.refresh_requested.emit)
        top_layout.addWidget(self._refresh_btn)

        hide_btn = QPushButton("隐藏到托盘")
        hide_btn.clicked.connect(self.hide_to_tray)
        top_layout.addWidget(hide_btn)

        settings_btn = QPushButton("设置与诊断")
        settings_btn.clicked.connect(self.settings_requested.emit)
        top_layout.addWidget(settings_btn)

        main_layout.addWidget(top_bar)

        # Dual-pane splitter body
        body_wrap = QWidget()
        body_layout = QHBoxLayout(body_wrap)
        body_layout.setContentsMargins(14, 12, 14, 14)
        body_layout.setSpacing(14)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(8)
        splitter.setChildrenCollapsible(False)

        # Left pane: filter pills + scrollable device cards
        left_pane = QWidget()
        left_layout = QVBoxLayout(left_pane)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)
        self._filter_buttons: dict[Optional[DeviceCategory], QPushButton] = {}
        for cat, label in (
            (None, "全部"),
            (DeviceCategory.MOUSE, "鼠标"),
            (DeviceCategory.HEADSET, "耳机"),
            (DeviceCategory.KEYBOARD, "键盘"),
        ):
            btn = QPushButton(label)
            btn.setProperty("filterTab", True)
            btn.setCheckable(True)
            btn.setChecked(cat is None)
            btn.clicked.connect(lambda _chk, c=cat: self._set_filter(c))
            filter_row.addWidget(btn)
            self._filter_buttons[cat] = btn
        filter_row.addStretch()
        left_layout.addLayout(filter_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._cards_host = QWidget()
        self._cards_layout = QVBoxLayout(self._cards_host)
        self._cards_layout.setContentsMargins(0, 2, 4, 8)
        self._cards_layout.setSpacing(9)
        self._cards_layout.addStretch()
        scroll.setWidget(self._cards_host)
        left_layout.addWidget(scroll, stretch=1)

        # Right pane: DeviceControlPanel
        self._control_panel = DeviceControlPanel(self._config)
        self._control_panel.param_apply_requested.connect(self.param_apply_requested.emit)
        self._control_panel.reload_params_requested.connect(self.reload_params_requested.emit)
        self._control_panel.pin_toggled.connect(self.pin_toggled.emit)
        self._control_panel.rename_requested.connect(self._prompt_rename)
        self._control_panel.change_icon_requested.connect(self._prompt_change_icon)
        self._control_panel.reset_icon_requested.connect(self.reset_icon_requested.emit)
        self._control_panel.device_threshold_changed.connect(self.device_threshold_changed.emit)

        splitter.addWidget(left_pane)
        splitter.addWidget(self._control_panel)
        splitter.setSizes([430, 530])
        body_layout.addWidget(splitter)
        main_layout.addWidget(body_wrap, stretch=1)

        # Floating bottom toast overlay
        self._toast = AnimatedToast(central)

    def _set_filter(self, category: Optional[DeviceCategory]) -> None:
        self._active_filter = category
        for cat, btn in self._filter_buttons.items():
            btn.setChecked(cat == category)
        self._render_cards()

    def set_scanning(self, scanning: bool) -> None:
        self._is_scanning = scanning
        self._refresh_btn.setEnabled(not scanning)
        self._refresh_btn.setText("扫描中..." if scanning else "↻ 立即刷新")

    def update_config(self, config: AppConfig) -> None:
        self._config = config
        self._control_panel.update_config(config)
        self._update_summary_styles()
        self._render_cards()

    def _update_summary_styles(self) -> None:
        col = "#CBD5E1" if self._config.theme != "light" else "#334155"
        for lbl in (self._sum_count_lbl, self._sum_lowest_lbl, self._sum_charge_lbl):
            lbl.setStyleSheet(f"font-size: 11.5px; font-weight: 600; color: {col};")

    def update_devices(self, devices: list[DeviceInfo], updated_at: datetime) -> None:
        self._devices = list(devices)
        self.set_scanning(False)
        visible = self._visible_devices()
        bat_devs = [d for d in visible if d.battery_percent is not None]
        chg_cnt = sum(1 for d in visible if d.status == BatteryStatus.CHARGING)
        lowest_str = (
            f"{min(d.battery_percent for d in bat_devs if d.battery_percent is not None)}%"
            if bat_devs
            else "--"
        )
        self._sum_count_lbl.setText(f"在线: {len(visible)} 台")
        self._sum_lowest_lbl.setText(f"最低电量: {lowest_str}")
        self._sum_charge_lbl.setText(f"充电中: {chg_cnt}")
        self._subtitle_lbl.setText(
            f"已识别 {len(visible)} 台外设（{len(bat_devs)} 台支持实时电量） · 更新于 {updated_at.strftime('%H:%M:%S')}"
        )

        # Preserve or auto-select first visible device
        visible_ids = [d.device_id for d in visible]
        if self._selected_id not in visible_ids:
            self._selected_id = visible_ids[0] if visible_ids else None

        self._render_cards()

        selected_dev = next((d for d in visible if d.device_id == self._selected_id), None)
        self._control_panel.set_device(selected_dev, force_reload=False)

    def set_device_params(self, device_id: str, params: list[DeviceParam]) -> None:
        self._control_panel.set_params(device_id, params)

    def show_control_result(self, result: ControlResult) -> None:
        self._toast.show_message(result.message, ok=result.ok)

    def show_toast(self, message: str, ok: bool = True) -> None:
        self._toast.show_message(message, ok=ok)

    def _visible_devices(self) -> list[DeviceInfo]:
        if self._config.show_wired_without_battery:
            return list(self._devices)
        return [
            d
            for d in self._devices
            if not (d.battery_percent is None and d.connection == ConnectionType.WIRED)
        ]

    def _clear_cards(self) -> None:
        self._cards.clear()
        while self._cards_layout.count() > 0:
            item = self._cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _render_cards(self) -> None:
        self._clear_cards()
        visible = self._visible_devices()

        counts = {
            None: len(visible),
            DeviceCategory.MOUSE: sum(1 for d in visible if d.category == DeviceCategory.MOUSE),
            DeviceCategory.HEADSET: sum(1 for d in visible if d.category == DeviceCategory.HEADSET),
            DeviceCategory.KEYBOARD: sum(1 for d in visible if d.category == DeviceCategory.KEYBOARD),
        }
        labels = {
            None: "全部",
            DeviceCategory.MOUSE: "鼠标",
            DeviceCategory.HEADSET: "耳机",
            DeviceCategory.KEYBOARD: "键盘",
        }
        for cat, btn in self._filter_buttons.items():
            btn.setText(f"{labels[cat]} ({counts[cat]})")

        filtered = (
            visible
            if self._active_filter is None
            else [d for d in visible if d.category == self._active_filter]
        )

        if not filtered:
            empty = QFrame()
            empty.setObjectName("EmptyCard")
            el = QVBoxLayout(empty)
            el.setContentsMargins(20, 36, 20, 36)
            el.setSpacing(8)
            t1 = QLabel("未找到匹配的外设设备")
            t1.setAlignment(Qt.AlignmentFlag.AlignCenter)
            t1.setStyleSheet("font-size: 14px; font-weight: 700;")
            t2 = QLabel(
                "请确保无线鼠标/耳机/键盘已开启电源、2.4GHz 接收器已插入，或蓝牙已完成配对连接。"
            )
            t2.setAlignment(Qt.AlignmentFlag.AlignCenter)
            t2.setWordWrap(True)
            t2.setStyleSheet("font-size: 12px; color: #94A3B8;")
            el.addWidget(t1)
            el.addWidget(t2)
            self._cards_layout.addWidget(empty)
            self._cards_layout.addStretch()
            return

        new_ids = {d.device_id for d in filtered}
        for idx, dev in enumerate(filtered):
            display_name = self._config.custom_names.get(dev.device_id, dev.name)
            custom_ico = self._config.custom_icons.get(dev.device_id, "")
            is_pinned = (
                self._config.tray_mode == "pinned"
                and self._config.pinned_device_id == dev.device_id
            )
            is_new = dev.device_id not in self._known_ids
            card = DeviceCard(
                dev,
                display_name=display_name,
                custom_icon_path=custom_ico,
                is_pinned=is_pinned,
                is_selected=(dev.device_id == self._selected_id),
                theme=self._config.theme,
                animate_entrance=is_new,
                entrance_delay_ms=min(idx * 45, 220),
            )
            card.selected.connect(self._on_card_selected)
            card.pin_toggled.connect(self.pin_toggled.emit)
            card.rename_requested.connect(self._prompt_rename)
            card.reset_name_requested.connect(self.reset_device_name_requested.emit)
            card.change_icon_requested.connect(self._prompt_change_icon)
            card.reset_icon_requested.connect(self.reset_icon_requested.emit)
            self._cards[dev.device_id] = card
            self._cards_layout.addWidget(card)

        self._known_ids.update(new_ids)
        self._cards_layout.addStretch()

    def _on_card_selected(self, device_id: str) -> None:
        self._selected_id = device_id
        for did, card in self._cards.items():
            card.set_selected_state(did == device_id)
        dev = next((d for d in self._devices if d.device_id == device_id), None)
        self._control_panel.set_device(dev, force_reload=False)

    def _prompt_rename(self, device_id: str, current_name: str) -> None:
        new_name, ok = QInputDialog.getText(
            self,
            "重命名设备别名",
            "请输入自定义设备显示名称：",
            text=current_name,
        )
        if ok and new_name.strip():
            self.rename_device_requested.emit(device_id, new_name.strip())

    def _prompt_change_icon(self, device_id: str) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择设备自定义图标图片",
            "",
            "图片文件 (*.png *.jpg *.jpeg *.webp *.bmp *.ico)",
        )
        if path:
            self.change_icon_requested.emit(device_id, path)

    def hide_to_tray(self) -> None:
        self.hide()
        if not self._shown_tray_hint:
            self._shown_tray_hint = True
            self.minimized_to_tray.emit()

    def show_and_activate(self) -> None:
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def toggle_visibility(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.show_and_activate()

    def prepare_force_quit(self) -> None:
        self._force_quit = True

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_toast") and self._toast.isVisible():
            self._toast._reposition()

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._force_quit and self._config.close_to_tray:
            event.ignore()
            self.hide_to_tray()
            return
        super().closeEvent(event)
