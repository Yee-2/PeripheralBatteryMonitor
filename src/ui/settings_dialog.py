"""Modern Fluent 2 card-based Settings, Desktop Pet config, Brands overview, and Live Diagnostics dialog."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.brands import SUPPORTED_BRANDS_SUMMARY
from src.config import AppConfig, clone_config
from src.ui.icons import render_ui_icon
from src.ui.theme import get_palette
from src.ui.widgets_animated import (
    AnimatedToggleSwitch,
    NoWheelComboBox,
    NoWheelSlider,
    NoWheelSpinBox,
)


def _make_setting_card(
    title: str,
    subtitle: str,
    control: QWidget,
    extra_control: Optional[QWidget] = None,
) -> QFrame:
    """Create a clean Fluent 2 style setting card row with title, hint, and right-aligned control."""
    card = QFrame()
    card.setObjectName("SettingCard")
    lay = QHBoxLayout(card)
    lay.setContentsMargins(14, 11, 14, 11)
    lay.setSpacing(14)

    text_col = QVBoxLayout()
    text_col.setSpacing(2)
    t_lbl = QLabel(title)
    t_lbl.setProperty("role", "paramLabel")
    s_lbl = QLabel(subtitle)
    s_lbl.setProperty("role", "hint")
    s_lbl.setWordWrap(True)
    text_col.addWidget(t_lbl)
    text_col.addWidget(s_lbl)
    lay.addLayout(text_col, stretch=1)

    if extra_control is not None:
        lay.addWidget(extra_control)
    lay.addWidget(control)
    return card


class SettingsDialog(QDialog):
    """Configuration, desktop pet settings, brand overview & device diagnostic dialog."""

    config_saved = pyqtSignal(object)  # AppConfig
    diagnostics_requested = pyqtSignal()

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = clone_config(config)
        self._diag_payload: dict = {}

        self.setWindowTitle("设置与设备诊断")
        self.resize(700, 580)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        pal = get_palette(self._config.theme)
        ic_sec = pal["text_secondary"]
        is_dark = self._config.theme != "light"

        self._tabs = QTabWidget()
        self._tabs.setIconSize(QSize(14, 14))
        root.addWidget(self._tabs, stretch=1)

        # Tab 1: General settings (card list)
        gen_scroll = QScrollArea()
        gen_scroll.setWidgetResizable(True)
        gen_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        gen_host = QWidget()
        gl = QVBoxLayout(gen_host)
        gl.setContentsMargins(4, 6, 6, 8)
        gl.setSpacing(8)

        self._poll_spin = NoWheelSpinBox()
        self._poll_spin.setRange(5, 300)
        self._poll_spin.setSingleStep(5)
        self._poll_spin.setSuffix(" 秒")
        self._poll_spin.setValue(self._config.poll_interval_sec)
        gl.addWidget(
            _make_setting_card(
                "电量轮询间隔",
                "后台自动扫描蓝牙与 2.4G 外设电量的时间间隔（5~300 秒）",
                self._poll_spin,
            )
        )

        self._notify_chk = AnimatedToggleSwitch()
        self._notify_chk.set_theme(is_dark)
        self._notify_chk.setCheckedNoAnim(self._config.enable_low_battery_notify)
        self._thresh_spin = NoWheelSpinBox()
        self._thresh_spin.setRange(5, 50)
        self._thresh_spin.setSingleStep(5)
        self._thresh_spin.setSuffix("% 以下")
        self._thresh_spin.setValue(self._config.low_battery_threshold)
        gl.addWidget(
            _make_setting_card(
                "低电量系统弹窗预警",
                "任一外设电量低于设定阈值时通过 Windows 通知提醒",
                self._notify_chk,
                extra_control=self._thresh_spin,
            )
        )

        self._close_tray_chk = AnimatedToggleSwitch()
        self._close_tray_chk.set_theme(is_dark)
        self._close_tray_chk.setCheckedNoAnim(self._config.close_to_tray)
        gl.addWidget(
            _make_setting_card(
                "关闭窗口时最小化到托盘",
                "点击右上角关闭按钮后保留后台实时电量监控与托盘图标",
                self._close_tray_chk,
            )
        )

        self._start_min_chk = AnimatedToggleSwitch()
        self._start_min_chk.set_theme(is_dark)
        self._start_min_chk.setCheckedNoAnim(self._config.start_minimized)
        gl.addWidget(
            _make_setting_card(
                "启动时静默进入系统托盘",
                "启动程序时不弹出主窗口，直接在系统托盘后台运行",
                self._start_min_chk,
            )
        )

        self._auto_start_chk = AnimatedToggleSwitch()
        self._auto_start_chk.set_theme(is_dark)
        self._auto_start_chk.setCheckedNoAnim(self._config.auto_start)
        gl.addWidget(
            _make_setting_card(
                "开机自动启动",
                "随 Windows 登录自动启动并静默驻留系统托盘",
                self._auto_start_chk,
            )
        )

        self._show_wired_chk = AnimatedToggleSwitch()
        self._show_wired_chk.set_theme(is_dark)
        self._show_wired_chk.setCheckedNoAnim(self._config.show_wired_without_battery)
        gl.addWidget(
            _make_setting_card(
                "显示有线供电外设",
                "在设备列表中展示无内置电池的常规有线键盘与鼠标",
                self._show_wired_chk,
            )
        )

        self._theme_combo = NoWheelComboBox()
        self._theme_combo.setMinimumWidth(210)
        self._theme_combo.addItem("深色主题 (Glass Slate Dark)", "dark")
        self._theme_combo.addItem("浅色主题 (Light Fluent)", "light")
        self._theme_combo.setCurrentIndex(1 if self._config.theme == "light" else 0)
        gl.addWidget(
            _make_setting_card(
                "界面外观主题",
                "切换深色护眼或浅色通透 Fluent 桌面视觉风格",
                self._theme_combo,
            )
        )

        self._tray_mode_combo = NoWheelComboBox()
        self._tray_mode_combo.setMinimumWidth(210)
        self._tray_mode_combo.addItem("自动显示最低电量设备", "lowest")
        self._tray_mode_combo.addItem("仅显示已置顶的指定设备", "pinned")
        self._tray_mode_combo.setCurrentIndex(1 if self._config.tray_mode == "pinned" else 0)
        gl.addWidget(
            _make_setting_card(
                "系统托盘数值策略",
                "选择托盘图标上实时展示最低电量还是固定置顶某一台设备",
                self._tray_mode_combo,
            )
        )

        gl.addStretch()
        gen_scroll.setWidget(gen_host)
        self._tabs.addTab(gen_scroll, render_ui_icon("settings", 14, ic_sec), "常规设置")

        # Tab 2: Desktop Pet Floating Widget (card list)
        pet_scroll = QScrollArea()
        pet_scroll.setWidgetResizable(True)
        pet_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pet_host = QWidget()
        pl = QVBoxLayout(pet_host)
        pl.setContentsMargins(4, 6, 6, 8)
        pl.setSpacing(8)

        self._pet_enabled_chk = AnimatedToggleSwitch()
        self._pet_enabled_chk.set_theme(is_dark)
        self._pet_enabled_chk.setCheckedNoAnim(self._config.floating_pet_enabled)
        pl.addWidget(
            _make_setting_card(
                "开启桌面宠物悬浮窗",
                "关闭后改为在屏幕边缘显示竖向电量条",
                self._pet_enabled_chk,
            )
        )

        self._pet_sidebar_chk = AnimatedToggleSwitch()
        self._pet_sidebar_chk.set_theme(is_dark)
        self._pet_sidebar_chk.setCheckedNoAnim(self._config.floating_sidebar_enabled)
        pl.addWidget(
            _make_setting_card(
                "隐藏桌宠时显示侧边栏",
                "桌宠关闭后，在屏幕边缘按设备显示竖向电量条；关闭此项则完全隐藏",
                self._pet_sidebar_chk,
            )
        )

        self._pet_mode_combo = NoWheelComboBox()
        self._pet_mode_combo.setMinimumWidth(210)
        self._pet_mode_combo.addItem("屏幕边缘贴靠（自动吸附）", "edge_dock")
        self._pet_mode_combo.addItem("固定屏幕位置（自由坐标）", "fixed")
        self._pet_mode_combo.setCurrentIndex(1 if self._config.floating_pet_mode == "fixed" else 0)
        pl.addWidget(
            _make_setting_card(
                "悬浮窗停靠模式",
                "边缘贴靠会在拖拽松手后自动吸附到最近屏幕边缘；固定模式停留在指定坐标",
                self._pet_mode_combo,
            )
        )

        self._pet_auto_peek_chk = AnimatedToggleSwitch()
        self._pet_auto_peek_chk.set_theme(is_dark)
        self._pet_auto_peek_chk.setCheckedNoAnim(self._config.floating_pet_auto_peek)
        pl.addWidget(
            _make_setting_card(
                "贴边后自动半隐收边",
                "贴靠左/右边缘且鼠标离开 1.5 秒后自动缩进半个身位减少遮挡",
                self._pet_auto_peek_chk,
            )
        )

        self._pet_lock_chk = AnimatedToggleSwitch()
        self._pet_lock_chk.set_theme(is_dark)
        self._pet_lock_chk.setCheckedNoAnim(self._config.floating_pet_lock_pos)
        pl.addWidget(
            _make_setting_card(
                "锁定悬浮窗位置",
                "开启后禁止鼠标拖拽移位，避免游戏或办公时误碰移动",
                self._pet_lock_chk,
            )
        )

        self._pet_keep_exp_chk = AnimatedToggleSwitch()
        self._pet_keep_exp_chk.set_theme(is_dark)
        self._pet_keep_exp_chk.setCheckedNoAnim(self._config.floating_pet_keep_expanded)
        pl.addWidget(
            _make_setting_card(
                "常驻展开设备电量面板",
                "无需悬停或点击，始终在桌宠旁展开所有已连接设备的电量列表",
                self._pet_keep_exp_chk,
            )
        )

        op_wrap = QWidget()
        op_row = QHBoxLayout(op_wrap)
        op_row.setContentsMargins(0, 0, 0, 0)
        op_row.setSpacing(10)
        self._pet_opacity_slider = NoWheelSlider(Qt.Orientation.Horizontal)
        self._pet_opacity_slider.setFixedWidth(150)
        self._pet_opacity_slider.setRange(40, 100)
        init_op = max(40, min(100, int(round(self._config.floating_pet_opacity * 100))))
        self._pet_opacity_slider.setValue(init_op)
        self._pet_opacity_lbl = QLabel(f"{init_op}%")
        self._pet_opacity_lbl.setProperty("role", "valueLabel")
        self._pet_opacity_lbl.setFixedWidth(40)
        self._pet_opacity_slider.valueChanged.connect(
            lambda v: self._pet_opacity_lbl.setText(f"{v}%")
        )
        op_row.addWidget(self._pet_opacity_slider)
        op_row.addWidget(self._pet_opacity_lbl)
        pl.addWidget(
            _make_setting_card(
                "悬浮窗不透明度",
                "调节桌宠在桌面背景上的透明度（40% ~ 100%）",
                op_wrap,
            )
        )

        self._pet_scale_combo = NoWheelComboBox()
        self._pet_scale_combo.setMinimumWidth(160)
        for label, val in (
            ("小巧 (85%)", 0.85),
            ("标准 (100%)", 1.0),
            ("较大 (120%)", 1.2),
            ("超大 (135%)", 1.35),
        ):
            self._pet_scale_combo.addItem(label, val)
        closest_idx = min(
            range(self._pet_scale_combo.count()),
            key=lambda i: abs(float(self._pet_scale_combo.itemData(i)) - self._config.floating_pet_scale),
        )
        self._pet_scale_combo.setCurrentIndex(closest_idx)
        pl.addWidget(
            _make_setting_card(
                "桌宠尺寸缩放",
                "根据显示器分辨率选择舒适的桌面宠物大小",
                self._pet_scale_combo,
            )
        )

        pl.addStretch()
        pet_scroll.setWidget(pet_host)
        self._tabs.addTab(pet_scroll, render_ui_icon("pet", 14, ic_sec), "桌面宠物")

        # Tab 3: Supported brands & protocols
        brand_tab = QWidget()
        bl = QVBoxLayout(brand_tab)
        bl.setContentsMargins(10, 10, 10, 10)
        bl.setSpacing(8)

        intro = QLabel(
            "支持连接方式：蓝牙 (Windows HFP / BLE GATT 0x180F) · 2.4GHz 无线接收器 · USB 有线直连\n"
            "注意：常规有线键盘/鼠标由 USB 直接供电而不带电池管理芯片，程序会将其识别为“有线供电”。"
        )
        intro.setWordWrap(True)
        intro.setProperty("role", "muted")
        bl.addWidget(intro)

        table = QTableWidget(len(SUPPORTED_BRANDS_SUMMARY), 2)
        table.setHorizontalHeaderLabels(["品牌 / 生态", "支持协议与连接方式"])
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        table.setAlternatingRowColors(True)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)

        for row_idx, item in enumerate(SUPPORTED_BRANDS_SUMMARY):
            table.setItem(row_idx, 0, QTableWidgetItem(item["brand"]))
            table.setItem(row_idx, 1, QTableWidgetItem(item["protocols"]))

        bl.addWidget(table)
        self._tabs.addTab(brand_tab, render_ui_icon("cpu", 14, ic_sec), "支持品牌")

        # Tab 4: Diagnostics
        self._diag_tab = QWidget()
        dl = QVBoxLayout(self._diag_tab)
        dl.setContentsMargins(10, 10, 10, 10)
        dl.setSpacing(8)

        diag_bar = QHBoxLayout()
        diag_hint = QLabel("展示当前本机枚举到的原始 HID 集合、蓝牙 PnP 节点及协议匹配日志：")
        diag_hint.setProperty("role", "muted")
        diag_bar.addWidget(diag_hint, stretch=1)

        refresh_diag_btn = QPushButton("刷新诊断")
        refresh_diag_btn.setProperty("btnRole", "secondary")
        refresh_diag_btn.setIcon(render_ui_icon("refresh", 14, ic_sec))
        refresh_diag_btn.setIconSize(QSize(14, 14))
        refresh_diag_btn.clicked.connect(self.diagnostics_requested.emit)
        diag_bar.addWidget(refresh_diag_btn)

        export_diag_btn = QPushButton("导出 JSON")
        export_diag_btn.setProperty("btnRole", "secondary")
        export_diag_btn.setIcon(render_ui_icon("download", 14, ic_sec))
        export_diag_btn.setIconSize(QSize(14, 14))
        export_diag_btn.clicked.connect(self._export_diagnostics)
        diag_bar.addWidget(export_diag_btn)
        dl.addLayout(diag_bar)

        self._diag_text = QPlainTextEdit()
        self._diag_text.setReadOnly(True)
        self._diag_text.setPlainText("正在加载诊断数据...")
        dl.addWidget(self._diag_text, stretch=1)
        self._tabs.addTab(self._diag_tab, render_ui_icon("activity", 14, ic_sec), "设备诊断")

        self._tab_icon_names = ["settings", "pet", "cpu", "activity"]
        self._tabs.currentChanged.connect(self._on_tab_changed)
        self._refresh_tab_icons(0)

        # Bottom action buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setProperty("btnRole", "secondary")
        cancel_btn.setIcon(render_ui_icon("close", 14, ic_sec))
        cancel_btn.setIconSize(QSize(14, 14))
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("保存并应用")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setIcon(render_ui_icon("save", 14, "#FFFFFF"))
        save_btn.setIconSize(QSize(14, 14))
        save_btn.clicked.connect(self._save_and_accept)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

    def _refresh_tab_icons(self, active_index: int) -> None:
        pal = get_palette(self._config.theme)
        ic_sec = pal["text_secondary"]
        for i, name in enumerate(self._tab_icon_names):
            col = "#FFFFFF" if i == active_index else ic_sec
            self._tabs.setTabIcon(i, render_ui_icon(name, 14, col))

    def _on_tab_changed(self, index: int) -> None:
        self._refresh_tab_icons(index)
        if self._tabs.widget(index) is self._diag_tab:
            self.diagnostics_requested.emit()

    def set_diagnostics(self, payload: dict) -> None:
        self._diag_payload = payload
        self._diag_text.setPlainText(json.dumps(payload, ensure_ascii=False, indent=2))

    def _export_diagnostics(self) -> None:
        if not self._diag_payload:
            QMessageBox.information(self, "提示", "暂无诊断数据，请先点击“刷新诊断”。")
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出设备诊断报告",
            str(Path.home() / "peripheral_diagnostics.json"),
            "JSON Files (*.json)",
        )
        if file_path:
            Path(file_path).write_text(
                json.dumps(self._diag_payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            QMessageBox.information(self, "导出成功", f"诊断报告已保存至：\n{file_path}")

    def _save_and_accept(self) -> None:
        self._config.poll_interval_sec = int(self._poll_spin.value())
        self._config.enable_low_battery_notify = bool(self._notify_chk.isChecked())
        self._config.low_battery_threshold = int(self._thresh_spin.value())
        self._config.close_to_tray = bool(self._close_tray_chk.isChecked())
        self._config.start_minimized = bool(self._start_min_chk.isChecked())
        self._config.auto_start = bool(self._auto_start_chk.isChecked())
        self._config.show_wired_without_battery = bool(self._show_wired_chk.isChecked())
        self._config.theme = str(self._theme_combo.currentData())
        self._config.tray_mode = str(self._tray_mode_combo.currentData())

        self._config.floating_pet_enabled = bool(self._pet_enabled_chk.isChecked())
        self._config.floating_sidebar_enabled = bool(self._pet_sidebar_chk.isChecked())
        self._config.floating_pet_mode = str(self._pet_mode_combo.currentData())
        self._config.floating_pet_auto_peek = bool(self._pet_auto_peek_chk.isChecked())
        self._config.floating_pet_lock_pos = bool(self._pet_lock_chk.isChecked())
        self._config.floating_pet_keep_expanded = bool(self._pet_keep_exp_chk.isChecked())
        self._config.floating_pet_opacity = float(self._pet_opacity_slider.value()) / 100.0
        self._config.floating_pet_scale = float(self._pet_scale_combo.currentData())

        self._config.sanitize()
        self.config_saved.emit(self._config)
        self.accept()
