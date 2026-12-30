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
    QLineEdit,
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
from src.config import (
    AppConfig,
    clone_config,
    export_config,
    import_config,
    reset_config,
)
from src.core.diagnostics import sanitize_diagnostics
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
    """Create a spacious Fluent setting card row with title, hint, and right-aligned control."""
    card = QFrame()
    card.setObjectName("SettingCard")
    lay = QHBoxLayout(card)
    lay.setContentsMargins(16, 13, 16, 13)
    lay.setSpacing(16)

    text_col = QVBoxLayout()
    text_col.setSpacing(3)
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


def _make_group_heading(title: str) -> QLabel:
    lbl = QLabel(title)
    lbl.setProperty("role", "sectionTitle")
    lbl.setContentsMargins(4, 10, 0, 2)
    return lbl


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
        self._tabs.setIconSize(QSize(16, 16))
        root.addWidget(self._tabs, stretch=1)

        # Tab 1: General settings (card list)
        gen_scroll = QScrollArea()
        gen_scroll.setWidgetResizable(True)
        gen_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        gen_host = QWidget()
        gl = QVBoxLayout(gen_host)
        gl.setContentsMargins(6, 8, 8, 12)
        gl.setSpacing(10)

        gl.addWidget(_make_group_heading("监控与通知"))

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

        gl.addWidget(_make_group_heading("外观与托盘"))
        self._theme_combo = NoWheelComboBox()
        self._theme_combo.setMinimumWidth(220)
        self._theme_combo.addItem("浅色主题 (Indigo Fluent Light)", "light")
        self._theme_combo.addItem("深色主题 (Indigo Slate Dark)", "dark")
        self._theme_combo.setCurrentIndex(1 if self._config.theme == "dark" else 0)
        gl.addWidget(
            _make_setting_card(
                "界面外观主题",
                "切换清新蓝紫浅色或深邃蓝紫深色桌面视觉风格",
                self._theme_combo,
            )
        )

        self._tray_display_combo = NoWheelComboBox()
        self._tray_display_combo.setMinimumWidth(220)
        for lbl, mode in (
            ("智能模式（猫耳动态电量格）", "smart"),
            ("纯数字模式（直接显示百分比）", "numeric"),
            ("设备图标模式（鼠标/耳机/键盘）", "device"),
            ("品牌图标模式（固定猫耳电池）", "brand"),
        ):
            self._tray_display_combo.addItem(lbl, mode)
        td_idx = {"smart": 0, "numeric": 1, "device": 2, "brand": 3}.get(
            self._config.tray_display_mode, 0
        )
        self._tray_display_combo.setCurrentIndex(td_idx)
        gl.addWidget(
            _make_setting_card(
                "托盘图标显示模式",
                "自定义 Windows 系统托盘区猫耳动态图标的表现形式，自动适配深浅任务栏",
                self._tray_display_combo,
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

        # Smart notifications
        self._full_notify_chk = AnimatedToggleSwitch()
        self._full_notify_chk.set_theme(is_dark)
        self._full_notify_chk.setCheckedNoAnim(self._config.notify_full_charge)
        gl.addWidget(
            _make_setting_card(
                "充满电提醒",
                "设备由充电状态达到 100% / 已充满时发出通知",
                self._full_notify_chk,
            )
        )

        self._disc_notify_chk = AnimatedToggleSwitch()
        self._disc_notify_chk.set_theme(is_dark)
        self._disc_notify_chk.setCheckedNoAnim(self._config.notify_disconnect)
        gl.addWidget(
            _make_setting_card(
                "设备断开提醒",
                "无线设备从在线变为离线或休眠时发出提示（含防抖冷却）",
                self._disc_notify_chk,
            )
        )

        self._reconn_notify_chk = AnimatedToggleSwitch()
        self._reconn_notify_chk.set_theme(is_dark)
        self._reconn_notify_chk.setCheckedNoAnim(self._config.notify_reconnect)
        gl.addWidget(
            _make_setting_card(
                "设备重连提醒",
                "外设恢复在线连接时显示提示及当前电量",
                self._reconn_notify_chk,
            )
        )

        quiet_wrap = QWidget()
        quiet_row = QHBoxLayout(quiet_wrap)
        quiet_row.setContentsMargins(0, 0, 0, 0)
        quiet_row.setSpacing(6)
        self._quiet_start_edit = QLineEdit(self._config.quiet_hours_start)
        self._quiet_start_edit.setFixedWidth(64)
        self._quiet_start_edit.setPlaceholderText("23:00")
        quiet_dash = QLabel("至")
        quiet_dash.setProperty("role", "muted")
        self._quiet_end_edit = QLineEdit(self._config.quiet_hours_end)
        self._quiet_end_edit.setFixedWidth(64)
        self._quiet_end_edit.setPlaceholderText("08:00")
        quiet_row.addWidget(self._quiet_start_edit)
        quiet_row.addWidget(quiet_dash)
        quiet_row.addWidget(self._quiet_end_edit)

        self._quiet_chk = AnimatedToggleSwitch()
        self._quiet_chk.set_theme(is_dark)
        self._quiet_chk.setCheckedNoAnim(self._config.quiet_hours_enabled)
        gl.addWidget(
            _make_setting_card(
                "免打扰时段",
                "在设定时间段内静默所有低电量与状态弹窗提醒（HH:MM 格式）",
                self._quiet_chk,
                extra_control=quiet_wrap,
            )
        )

        # Low-power mode
        self._low_power_chk = AnimatedToggleSwitch()
        self._low_power_chk.set_theme(is_dark)
        self._low_power_chk.setCheckedNoAnim(self._config.low_power_mode)
        gl.addWidget(
            _make_setting_card(
                "低功耗动效与后台节能模式",
                "关闭桌宠悬停与眨眼循环动画，并在主窗口隐藏时适度放宽轮询间隔",
                self._low_power_chk,
            )
        )

        gl.addWidget(_make_group_heading("数据与维护"))
        # Hidden device restore
        hidden_cnt = len(self._config.hidden_device_ids)
        self._restore_hidden_btn = QPushButton(
            f"恢复全部 ({hidden_cnt})" if hidden_cnt else "无隐藏设备"
        )
        self._restore_hidden_btn.setProperty("btnRole", "secondary")
        self._restore_hidden_btn.setFixedHeight(34)
        self._restore_hidden_btn.setEnabled(hidden_cnt > 0)
        self._restore_hidden_btn.clicked.connect(self._restore_hidden_devices)
        gl.addWidget(
            _make_setting_card(
                "已隐藏的设备",
                "恢复在设备列表右键菜单中隐藏的所有外设卡片",
                self._restore_hidden_btn,
            )
        )

        # Config import / export / reset
        cfg_wrap = QWidget()
        cfg_row = QHBoxLayout(cfg_wrap)
        cfg_row.setContentsMargins(0, 0, 0, 0)
        cfg_row.setSpacing(6)
        exp_btn = QPushButton("导出配置")
        exp_btn.setProperty("btnRole", "secondary")
        exp_btn.setFixedHeight(34)
        exp_btn.clicked.connect(self._export_config)
        imp_btn = QPushButton("导入配置")
        imp_btn.setProperty("btnRole", "secondary")
        imp_btn.setFixedHeight(34)
        imp_btn.clicked.connect(self._import_config)
        rst_btn = QPushButton("恢复默认")
        rst_btn.setProperty("btnRole", "secondary")
        rst_btn.setFixedHeight(34)
        rst_btn.clicked.connect(self._reset_defaults)
        cfg_row.addWidget(exp_btn)
        cfg_row.addWidget(imp_btn)
        cfg_row.addWidget(rst_btn)
        gl.addWidget(
            _make_setting_card(
                "配置备份与重置",
                "导出/导入 config.json 配置文件，或一键恢复出厂默认设置",
                cfg_wrap,
            )
        )

        gl.addStretch()
        gen_scroll.setWidget(gen_host)
        self._tabs.addTab(gen_scroll, render_ui_icon("settings", 16, ic_sec), "常规设置")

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
                "开启/关闭桌宠",
                "关闭后桌面不显示桌宠、紧凑电量条或设备面板；后台监控与系统托盘照常运行",
                self._pet_enabled_chk,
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
                "贴边自动收起桌宠",
                "贴靠任一屏幕边缘并离开 1.5 秒后，仅显示设备电量条；悬停电量条可恢复完整桌宠。固定位置模式下不执行自动收起",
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

        self._pet_rail_layout_combo = NoWheelComboBox()
        self._pet_rail_layout_combo.setMinimumWidth(160)
        self._pet_rail_layout_combo.addItem("随停靠边缘自动", "auto")
        self._pet_rail_layout_combo.addItem("强制纵向排列", "vertical")
        self._pet_rail_layout_combo.addItem("强制横向排列", "horizontal")
        rail_idx = {"auto": 0, "vertical": 1, "horizontal": 2}.get(self._config.pet_rail_layout, 0)
        self._pet_rail_layout_combo.setCurrentIndex(rail_idx)
        pl.addWidget(
            _make_setting_card(
                "极简电量条排列方向",
                "选择桌宠贴边收起后的紧凑电量条是随边缘自动切换还是固定横/纵排布",
                self._pet_rail_layout_combo,
            )
        )

        pl.addStretch()
        pet_scroll.setWidget(pet_host)
        self._tabs.addTab(pet_scroll, render_ui_icon("pet", 16, ic_sec), "桌面宠物")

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
        self._tabs.addTab(brand_tab, render_ui_icon("cpu", 16, ic_sec), "支持品牌")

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
        refresh_diag_btn.setIcon(render_ui_icon("refresh", 16, ic_sec))
        refresh_diag_btn.setIconSize(QSize(16, 16))
        refresh_diag_btn.clicked.connect(self.diagnostics_requested.emit)
        diag_bar.addWidget(refresh_diag_btn)

        export_diag_btn = QPushButton("导出 JSON")
        export_diag_btn.setProperty("btnRole", "secondary")
        export_diag_btn.setIcon(render_ui_icon("download", 16, ic_sec))
        export_diag_btn.setIconSize(QSize(16, 16))
        export_diag_btn.clicked.connect(self._export_diagnostics)
        diag_bar.addWidget(export_diag_btn)
        dl.addLayout(diag_bar)

        sanitize_row = QHBoxLayout()
        sanitize_lbl = QLabel("导出时自动脱敏（隐藏蓝牙 MAC 地址与序列号）")
        sanitize_lbl.setProperty("role", "muted")
        self._sanitize_diag_chk = AnimatedToggleSwitch()
        self._sanitize_diag_chk.set_theme(is_dark)
        self._sanitize_diag_chk.setCheckedNoAnim(self._config.sanitize_diagnostics_export)
        sanitize_row.addWidget(sanitize_lbl, stretch=1)
        sanitize_row.addWidget(self._sanitize_diag_chk)
        dl.addLayout(sanitize_row)

        self._diag_text = QPlainTextEdit()
        self._diag_text.setReadOnly(True)
        self._diag_text.setPlainText("正在加载诊断数据...")
        dl.addWidget(self._diag_text, stretch=1)
        self._tabs.addTab(self._diag_tab, render_ui_icon("activity", 16, ic_sec), "设备诊断")

        self._tab_icon_names = ["settings", "pet", "cpu", "activity"]
        self._tabs.currentChanged.connect(self._on_tab_changed)
        self._refresh_tab_icons(0)

        # Bottom action buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setProperty("btnRole", "secondary")
        cancel_btn.setIcon(render_ui_icon("close", 16, ic_sec))
        cancel_btn.setIconSize(QSize(16, 16))
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("保存并应用")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setIcon(render_ui_icon("save", 16, "#FFFFFF"))
        save_btn.setIconSize(QSize(16, 16))
        save_btn.clicked.connect(self._save_and_accept)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

    def _refresh_tab_icons(self, active_index: int) -> None:
        pal = get_palette(self._config.theme)
        ic_sec = pal["text_secondary"]
        for i, name in enumerate(self._tab_icon_names):
            col = "#FFFFFF" if i == active_index else ic_sec
            self._tabs.setTabIcon(i, render_ui_icon(name, 16, col))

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
            payload = (
                sanitize_diagnostics(self._diag_payload)
                if self._sanitize_diag_chk.isChecked()
                else self._diag_payload
            )
            Path(file_path).write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            tag = "（已脱敏）" if self._sanitize_diag_chk.isChecked() else ""
            QMessageBox.information(self, "导出成功", f"诊断报告{tag}已保存至：\n{file_path}")

    def _restore_hidden_devices(self) -> None:
        self._config.hidden_device_ids.clear()
        self._restore_hidden_btn.setText("已标记恢复（保存生效）")
        self._restore_hidden_btn.setEnabled(False)

    def _export_config(self) -> None:
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出配置文件",
            str(Path.home() / "peripheral_battery_config.json"),
            "JSON Files (*.json)",
        )
        if file_path:
            try:
                export_config(self._config, Path(file_path))
                QMessageBox.information(self, "导出成功", f"配置已导出至：\n{file_path}")
            except Exception as exc:
                QMessageBox.warning(self, "导出失败", str(exc))

    def _import_config(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "导入配置文件",
            "",
            "JSON Files (*.json)",
        )
        if file_path:
            try:
                imported = import_config(Path(file_path))
                self._config = imported
                self.config_saved.emit(self._config)
                QMessageBox.information(self, "导入成功", "配置已导入并生效。")
                self.accept()
            except Exception as exc:
                QMessageBox.warning(self, "导入失败", f"配置文件无效：{exc}")

    def _reset_defaults(self) -> None:
        ans = QMessageBox.question(
            self,
            "恢复默认设置",
            "确定将所有设置恢复为默认值吗？（不会删除已保存的历史电量记录）",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self._config = reset_config()
            self.config_saved.emit(self._config)
            self.accept()

    def _save_and_accept(self) -> None:
        self._config.poll_interval_sec = int(self._poll_spin.value())
        self._config.enable_low_battery_notify = bool(self._notify_chk.isChecked())
        self._config.low_battery_threshold = int(self._thresh_spin.value())
        self._config.notify_full_charge = bool(self._full_notify_chk.isChecked())
        self._config.notify_disconnect = bool(self._disc_notify_chk.isChecked())
        self._config.notify_reconnect = bool(self._reconn_notify_chk.isChecked())
        self._config.quiet_hours_enabled = bool(self._quiet_chk.isChecked())
        self._config.quiet_hours_start = self._quiet_start_edit.text().strip() or "23:00"
        self._config.quiet_hours_end = self._quiet_end_edit.text().strip() or "08:00"
        self._config.close_to_tray = bool(self._close_tray_chk.isChecked())
        self._config.start_minimized = bool(self._start_min_chk.isChecked())
        self._config.auto_start = bool(self._auto_start_chk.isChecked())
        self._config.show_wired_without_battery = bool(self._show_wired_chk.isChecked())
        self._config.low_power_mode = bool(self._low_power_chk.isChecked())
        self._config.sanitize_diagnostics_export = bool(self._sanitize_diag_chk.isChecked())
        self._config.theme = str(self._theme_combo.currentData())
        self._config.tray_display_mode = str(self._tray_display_combo.currentData())
        self._config.tray_mode = str(self._tray_mode_combo.currentData())

        self._config.floating_pet_enabled = bool(self._pet_enabled_chk.isChecked())
        self._config.floating_pet_mode = str(self._pet_mode_combo.currentData())
        self._config.floating_pet_auto_peek = bool(self._pet_auto_peek_chk.isChecked())
        self._config.floating_pet_lock_pos = bool(self._pet_lock_chk.isChecked())
        self._config.floating_pet_keep_expanded = bool(self._pet_keep_exp_chk.isChecked())
        self._config.floating_pet_opacity = float(self._pet_opacity_slider.value()) / 100.0
        self._config.floating_pet_scale = float(self._pet_scale_combo.currentData())
        self._config.pet_rail_layout = str(self._pet_rail_layout_combo.currentData())

        self._config.sanitize()
        self.config_saved.emit(self._config)
        self.accept()
