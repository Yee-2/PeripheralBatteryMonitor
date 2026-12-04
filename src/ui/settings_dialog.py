"""Settings, desktop pet configuration, supported brands overview, and live device diagnostics dialog."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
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
from src.ui.widgets_animated import NoWheelComboBox, NoWheelSlider, NoWheelSpinBox


class SettingsDialog(QDialog):
    """Configuration, desktop pet settings, brand overview & device diagnostic dialog."""

    config_saved = pyqtSignal(object)  # AppConfig
    diagnostics_requested = pyqtSignal()

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = clone_config(config)
        self._diag_payload: dict = {}

        self.setWindowTitle("设置与设备诊断")
        self.resize(670, 560)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        self._tabs = QTabWidget()
        root.addWidget(self._tabs, stretch=1)

        # Tab 1: General settings
        gen_tab = QWidget()
        form = QFormLayout(gen_tab)
        form.setSpacing(12)
        form.setContentsMargins(16, 16, 16, 16)

        self._poll_spin = NoWheelSpinBox()
        self._poll_spin.setRange(5, 300)
        self._poll_spin.setSuffix(" 秒")
        self._poll_spin.setValue(self._config.poll_interval_sec)
        form.addRow("电量轮询间隔：", self._poll_spin)

        notify_row = QHBoxLayout()
        self._notify_chk = QCheckBox("启用系统低电量提醒弹窗")
        self._notify_chk.setChecked(self._config.enable_low_battery_notify)
        self._thresh_spin = NoWheelSpinBox()
        self._thresh_spin.setRange(5, 50)
        self._thresh_spin.setSuffix(" % 以下提醒")
        self._thresh_spin.setValue(self._config.low_battery_threshold)
        notify_row.addWidget(self._notify_chk)
        notify_row.addWidget(self._thresh_spin)
        notify_row.addStretch()
        form.addRow("低电量预警：", notify_row)

        self._close_tray_chk = QCheckBox("点击右上角关闭按钮时隐藏到 Windows 系统托盘")
        self._close_tray_chk.setChecked(self._config.close_to_tray)
        form.addRow("关闭行为：", self._close_tray_chk)

        self._start_min_chk = QCheckBox("启动程序时直接最小化到托盘")
        self._start_min_chk.setChecked(self._config.start_minimized)
        form.addRow("启动窗口：", self._start_min_chk)

        self._auto_start_chk = QCheckBox("开机自动启动（随 Windows 登录静默进入托盘）")
        self._auto_start_chk.setChecked(self._config.auto_start)
        form.addRow("开机自启：", self._auto_start_chk)

        self._show_wired_chk = QCheckBox("显示不支持电量读取的有线外设（如常规有线键盘/鼠标）")
        self._show_wired_chk.setChecked(self._config.show_wired_without_battery)
        form.addRow("有线设备：", self._show_wired_chk)

        self._theme_combo = NoWheelComboBox()
        self._theme_combo.addItem("深色主题 (Glass Slate Dark)", "dark")
        self._theme_combo.addItem("浅色主题 (Light Fluent)", "light")
        self._theme_combo.setCurrentIndex(1 if self._config.theme == "light" else 0)
        form.addRow("界面主题：", self._theme_combo)

        self._tray_mode_combo = NoWheelComboBox()
        self._tray_mode_combo.addItem("自动显示当前最低电量设备", "lowest")
        self._tray_mode_combo.addItem("仅显示已置顶的指定设备", "pinned")
        self._tray_mode_combo.setCurrentIndex(1 if self._config.tray_mode == "pinned" else 0)
        form.addRow("托盘图标：", self._tray_mode_combo)

        self._tabs.addTab(gen_tab, "常规设置")

        # Tab 2: Desktop Pet Floating Widget
        pet_tab = QWidget()
        pform = QFormLayout(pet_tab)
        pform.setSpacing(12)
        pform.setContentsMargins(16, 16, 16, 16)

        self._pet_enabled_chk = QCheckBox("开启桌面宠物电量悬浮窗（置顶透明萌宠）")
        self._pet_enabled_chk.setChecked(self._config.floating_pet_enabled)
        pform.addRow("悬浮窗开关：", self._pet_enabled_chk)

        self._pet_mode_combo = NoWheelComboBox()
        self._pet_mode_combo.addItem("屏幕边缘贴靠（拖拽松手自动吸附最近边缘）", "edge_dock")
        self._pet_mode_combo.addItem("固定屏幕位置（自由停留在任意指定坐标）", "fixed")
        self._pet_mode_combo.setCurrentIndex(1 if self._config.floating_pet_mode == "fixed" else 0)
        pform.addRow("停靠模式：", self._pet_mode_combo)

        self._pet_auto_peek_chk = QCheckBox("贴靠左右边缘时离开 1.5 秒自动半隐收边")
        self._pet_auto_peek_chk.setChecked(self._config.floating_pet_auto_peek)
        pform.addRow("贴边半隐：", self._pet_auto_peek_chk)

        self._pet_lock_chk = QCheckBox("锁定当前位置（防止游戏或办公时鼠标误拖移位）")
        self._pet_lock_chk.setChecked(self._config.floating_pet_lock_pos)
        pform.addRow("位置锁定：", self._pet_lock_chk)

        self._pet_keep_exp_chk = QCheckBox("常驻展开全部设备电量卡片列表")
        self._pet_keep_exp_chk.setChecked(self._config.floating_pet_keep_expanded)
        pform.addRow("展开行为：", self._pet_keep_exp_chk)

        op_row = QHBoxLayout()
        op_row.setSpacing(10)
        self._pet_opacity_slider = NoWheelSlider(Qt.Orientation.Horizontal)
        self._pet_opacity_slider.setRange(40, 100)
        init_op = max(40, min(100, int(round(self._config.floating_pet_opacity * 100))))
        self._pet_opacity_slider.setValue(init_op)
        self._pet_opacity_lbl = QLabel(f"{init_op}%")
        self._pet_opacity_lbl.setProperty("role", "valueLabel")
        self._pet_opacity_slider.valueChanged.connect(
            lambda v: self._pet_opacity_lbl.setText(f"{v}%")
        )
        op_row.addWidget(self._pet_opacity_slider, stretch=1)
        op_row.addWidget(self._pet_opacity_lbl)
        pform.addRow("悬浮窗透明度：", op_row)

        self._pet_scale_combo = NoWheelComboBox()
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
        pform.addRow("桌宠尺寸缩放：", self._pet_scale_combo)

        pet_tip = QLabel("提示：鼠标悬停或单击桌面宠物可展开所有外设详细电量，点击设备即可直接定位到控制面板。")
        pet_tip.setWordWrap(True)
        pet_tip.setProperty("role", "hint")
        pform.addRow("", pet_tip)

        self._tabs.addTab(pet_tab, "桌面宠物")

        # Tab 3: Supported brands & protocols
        brand_tab = QWidget()
        bl = QVBoxLayout(brand_tab)
        bl.setContentsMargins(12, 12, 12, 12)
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
        self._tabs.addTab(brand_tab, "支持品牌")

        # Tab 4: Diagnostics
        self._diag_tab = QWidget()
        dl = QVBoxLayout(self._diag_tab)
        dl.setContentsMargins(12, 12, 12, 12)
        dl.setSpacing(8)

        diag_bar = QHBoxLayout()
        diag_hint = QLabel("展示当前本机枚举到的原始 HID 集合、蓝牙 PnP 节点及协议匹配日志：")
        diag_hint.setProperty("role", "muted")
        diag_bar.addWidget(diag_hint, stretch=1)

        pal = get_palette(self._config.theme)
        refresh_diag_btn = QPushButton("刷新诊断")
        refresh_diag_btn.setIcon(render_ui_icon("refresh", 14, pal["text_secondary"]))
        refresh_diag_btn.setIconSize(QSize(14, 14))
        refresh_diag_btn.clicked.connect(self.diagnostics_requested.emit)
        diag_bar.addWidget(refresh_diag_btn)

        export_diag_btn = QPushButton("导出 JSON")
        export_diag_btn.clicked.connect(self._export_diagnostics)
        diag_bar.addWidget(export_diag_btn)
        dl.addLayout(diag_bar)

        self._diag_text = QPlainTextEdit()
        self._diag_text.setReadOnly(True)
        self._diag_text.setPlainText("正在加载诊断数据...")
        dl.addWidget(self._diag_text, stretch=1)
        self._tabs.addTab(self._diag_tab, "设备诊断")

        self._tabs.currentChanged.connect(self._on_tab_changed)

        # Bottom action buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("保存并应用")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setIcon(render_ui_icon("save", 14, "#FFFFFF"))
        save_btn.setIconSize(QSize(14, 14))
        save_btn.clicked.connect(self._save_and_accept)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

    def _on_tab_changed(self, index: int) -> None:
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
        self._config.floating_pet_mode = str(self._pet_mode_combo.currentData())
        self._config.floating_pet_auto_peek = bool(self._pet_auto_peek_chk.isChecked())
        self._config.floating_pet_lock_pos = bool(self._pet_lock_chk.isChecked())
        self._config.floating_pet_keep_expanded = bool(self._pet_keep_exp_chk.isChecked())
        self._config.floating_pet_opacity = float(self._pet_opacity_slider.value()) / 100.0
        self._config.floating_pet_scale = float(self._pet_scale_combo.currentData())

        self._config.sanitize()
        self.config_saved.emit(self._config)
        self.accept()
