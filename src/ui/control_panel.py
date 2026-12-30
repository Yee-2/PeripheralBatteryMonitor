"""v3.2.0 Round 2 open hero & borderless hairline parameter panel mirroring PBM-UI-v32."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Optional

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFontMetrics, QGuiApplication
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.config import AppConfig
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.core.history import BatteryHistoryStore
from src.core.status import describe_device_battery, format_voltage
from src.models import DeviceInfo
from src.ui.brand_assets import get_device_illustration_pixmap
from src.ui.history_chart import BatteryHistoryChart
from src.ui.icons import render_ui_icon, render_ui_pixmap
from src.ui.theme import get_palette
from src.ui.widgets_animated import (
    AnimatedToggleSwitch,
    NoWheelSlider,
    NoWheelSpinBox,
    SegmentedBatteryIcon,
)


@dataclass
class _ParamRowBinding:
    key: str
    row_frame: QFrame
    dirty_badge: QLabel
    sync_widget: Callable[[Any], None]


class DeviceControlPanel(QWidget):
    """Open hero showcase (large product illustration + big %) + borderless hairline controls."""

    param_apply_requested = pyqtSignal(object, str, object)
    params_save_requested = pyqtSignal(object, dict)
    reload_params_requested = pyqtSignal(object)
    pin_toggled = pyqtSignal(str, bool)
    rename_requested = pyqtSignal(str, str)
    change_icon_requested = pyqtSignal(str)
    reset_icon_requested = pyqtSignal(str)
    device_threshold_changed = pyqtSignal(str, int)

    def __init__(
        self,
        config: AppConfig,
        history_store: Optional[BatteryHistoryStore] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._history_store = history_store
        self._history_window_hours = 24
        self._device: Optional[DeviceInfo] = None
        self._params: list[DeviceParam] = []
        self._saved_values: dict[str, Any] = {}
        self._draft_values: dict[str, Any] = {}
        self._bindings: dict[str, _ParamRowBinding] = {}
        self._loading = False
        self._saving = False
        self._build_ui()

    def set_history_store(self, store: BatteryHistoryStore) -> None:
        self._history_store = store
        if self._device is not None:
            self._refresh_history_view()
            self._refresh_info_view()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # ── Open Borderless Hero Device Showcase ──
        self._header_card = QWidget()
        hl = QHBoxLayout(self._header_card)
        hl.setContentsMargins(4, 8, 4, 8)
        hl.setSpacing(28)

        # Left: LARGE floating transparent 3D product illustration (216x168!)
        self._hero_art = QLabel()
        self._hero_art.setFixedSize(218, 170)
        self._hero_art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hl.addWidget(self._hero_art)

        # Right: Bold Name + ••• overflow menu | Calm status line | GIANT % + Segmented bar
        info_col = QVBoxLayout()
        info_col.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        info_col.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        self._name_lbl = QLabel("请选择左侧外设")
        self._name_lbl.setStyleSheet("font-size: 26px; font-weight: 800;")
        top_row.addWidget(self._name_lbl, stretch=1)

        self._overflow_btn = QPushButton("")
        self._overflow_btn.setProperty("btnRole", "icon")
        self._overflow_btn.setFixedSize(36, 36)
        self._overflow_btn.setIconSize(QSize(18, 18))
        self._overflow_btn.setToolTip("设备操作（读取参数 / 重命名 / 更换图标 / 置顶托盘）")
        self._overflow_btn.clicked.connect(self._show_device_overflow_menu)
        top_row.addWidget(self._overflow_btn)
        info_col.addLayout(top_row)

        self._subtitle_lbl = QLabel("")
        self._subtitle_lbl.setStyleSheet("font-size: 14px; font-weight: 500;")
        info_col.addWidget(self._subtitle_lbl)

        info_col.addSpacing(8)

        bat_row = QHBoxLayout()
        bat_row.setSpacing(16)
        bat_row.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self._hero_pct_lbl = QLabel("--")
        bat_row.addWidget(self._hero_pct_lbl)

        self._hero_seg_icon = SegmentedBatteryIcon(width=66, height=30)
        bat_row.addWidget(self._hero_seg_icon)

        self._hero_wired_ico = QLabel()
        self._hero_wired_ico.setFixedSize(30, 30)
        self._hero_wired_ico.setVisible(False)
        bat_row.addWidget(self._hero_wired_ico)

        bat_row.addStretch()
        info_col.addLayout(bat_row)

        # Compatibility hidden buttons used by existing API hooks
        self._reload_btn = QPushButton("读取参数")
        self._reload_btn.setIconSize(QSize(16, 16))
        self._reload_btn.setVisible(False)
        self._reload_btn.clicked.connect(self._on_reload_clicked)

        hl.addLayout(info_col, stretch=1)
        root.addWidget(self._header_card)

        # ── Clean Underline Sub-Tab Bar ──
        self._subtab_bar = QFrame()
        self._subtab_bar.setObjectName("SubTabBar")
        st_lay = QHBoxLayout(self._subtab_bar)
        st_lay.setContentsMargins(0, 0, 0, 0)
        st_lay.setSpacing(0)
        self._subtab_btns: list[QPushButton] = []
        for idx, lbl in enumerate(("参数控制", "电量历史", "设备信息")):
            btn = QPushButton(lbl)
            btn.setProperty("subTab", True)
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _chk, i=idx: self._switch_subtab(i))
            st_lay.addWidget(btn)
            self._subtab_btns.append(btn)
        st_lay.addStretch()
        root.addWidget(self._subtab_bar)

        self._stack = QStackedWidget()

        # Page 0: Open borderless hairline parameter rows
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._body = QWidget()
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(0, 4, 4, 12)
        self._body_layout.setSpacing(0)
        self._body_layout.addStretch()
        self._scroll.setWidget(self._body)
        self._stack.addWidget(self._scroll)

        # Page 1: Battery history
        self._history_page = self._build_history_page()
        self._stack.addWidget(self._history_page)

        # Page 2: Grouped Device Info (VID/PID, voltage, firmware live cleanly here!)
        self._info_page = self._build_info_page()
        self._stack.addWidget(self._info_page)

        root.addWidget(self._stack, stretch=1)

        # ── Auto-Hidden Hairline Bottom Save Bar (mirrors PBM-UI-v32) ──
        self._footer = QFrame()
        self._footer.setObjectName("StickyActionFooter")
        self._footer.setProperty("dirty", "false")
        fl = QHBoxLayout(self._footer)
        fl.setContentsMargins(4, 14, 4, 16)
        fl.setSpacing(12)

        self._dirty_status_lbl = QLabel("已与设备同步")
        self._dirty_status_lbl.setStyleSheet("font-size: 13px; font-weight: 500;")
        fl.addWidget(self._dirty_status_lbl, stretch=1)

        self._discard_btn = QPushButton("撤销")
        self._discard_btn.setProperty("btnRole", "secondary")
        self._discard_btn.setMinimumWidth(84)
        self._discard_btn.clicked.connect(self.discard_changes)
        fl.addWidget(self._discard_btn)

        self._save_btn = QPushButton("保存更改")
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.setMinimumWidth(116)
        self._save_btn.clicked.connect(self.save_changes)
        fl.addWidget(self._save_btn)

        self._footer.hide()
        root.addWidget(self._footer)
        self._refresh_action_icons()
        self._set_empty_state()

    def _show_device_overflow_menu(self) -> None:
        if self._device is None:
            return
        pal = get_palette(self._config.theme)
        ic_col = pal["text_secondary"]
        menu = QMenu(self)

        reload_act = QAction(render_ui_icon("refresh", 14, ic_col), "重新读取设备参数", menu)
        reload_act.triggered.connect(self._on_reload_clicked)
        menu.addAction(reload_act)

        menu.addSeparator()
        rename_act = QAction(render_ui_icon("rename", 14, ic_col), "重命名设备别名", menu)
        rename_act.triggered.connect(self._on_rename_clicked)
        menu.addAction(rename_act)

        icon_act = QAction(render_ui_icon("image", 14, ic_col), "更换自定义设备图片...", menu)
        icon_act.triggered.connect(self._on_change_icon_clicked)
        menu.addAction(icon_act)

        if self._device.device_id in self._config.custom_icons:
            rst_ico = QAction(render_ui_icon("undo", 14, ic_col), "恢复默认插图", menu)
            rst_ico.triggered.connect(lambda: self.reset_icon_requested.emit(self._device.device_id))
            menu.addAction(rst_ico)

        disp = describe_device_battery(self._device, low_threshold=self._config.low_battery_threshold)
        if disp.show_pin:
            is_pinned = (
                self._config.tray_mode == "pinned"
                and self._config.pinned_device_id == self._device.device_id
            )
            pin_act = QAction(
                render_ui_icon("pin_filled" if is_pinned else "pin", 14, pal["accent"] if is_pinned else ic_col),
                "取消托盘置顶" if is_pinned else "置顶显示到系统托盘",
                menu,
            )
            pin_act.triggered.connect(lambda: self.pin_toggled.emit(self._device.device_id, not is_pinned))
            menu.addAction(pin_act)

        menu.exec(self._overflow_btn.mapToGlobal(self._overflow_btn.rect().bottomLeft()))

    def _refresh_action_icons(self) -> None:
        pal = get_palette(self._config.theme)
        self._overflow_btn.setIcon(render_ui_icon("more", 18, pal["text_secondary"]))
        self._reload_btn.setIcon(render_ui_icon("refresh", 16, pal["text_secondary"]))

    def _switch_subtab(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        for i, btn in enumerate(self._subtab_btns):
            btn.blockSignals(True)
            btn.setChecked(i == index)
            btn.blockSignals(False)
        if index == 1:
            self._refresh_history_view()
        elif index == 2:
            self._refresh_info_view()
        if self._device is not None:
            self._footer.setVisible(self.has_unsaved_changes() or self._loading or self._saving)

    def _build_history_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 2, 12)
        lay.setSpacing(12)

        top_row = QHBoxLayout()
        hdr = QLabel("电量变化趋势与续航估算")
        hdr.setProperty("role", "sectionTitle")
        top_row.addWidget(hdr)
        pal_h = get_palette(self._config.theme)
        for txt, col_hex in (
            ("● 放电", pal_h["accent"]),
            ("● 充电", pal_h["warning"]),
            ("┄ 休眠/断开", pal_h["text_muted"]),
        ):
            lg = QLabel(txt)
            lg.setStyleSheet(f"color: {col_hex}; font-size: 11px; font-weight: 600; margin-left: 8px;")
            top_row.addWidget(lg)
        top_row.addStretch()

        seg = QFrame()
        seg.setObjectName("SegmentedBar")
        seg_l = QHBoxLayout(seg)
        seg_l.setContentsMargins(0, 0, 0, 0)
        seg_l.setSpacing(0)
        self._btn_24h = QPushButton("24 小时")
        self._btn_24h.setProperty("segmented", True)
        self._btn_24h.setProperty("segPos", "first")
        self._btn_24h.setCheckable(True)
        self._btn_24h.setChecked(True)
        self._btn_24h.clicked.connect(lambda: self._set_history_window(24))
        self._btn_7d = QPushButton("7 天")
        self._btn_7d.setProperty("segmented", True)
        self._btn_7d.setProperty("segPos", "last")
        self._btn_7d.setCheckable(True)
        self._btn_7d.clicked.connect(lambda: self._set_history_window(24 * 7))
        seg_l.addWidget(self._btn_24h)
        seg_l.addWidget(self._btn_7d)
        top_row.addWidget(seg)
        lay.addLayout(top_row)

        self._history_chart = BatteryHistoryChart()
        self._history_chart.set_theme(self._config.theme)
        lay.addWidget(self._history_chart)

        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(10)
        self._kpi_eta = self._make_kpi_card("预计剩余续航", "数据积累中")
        self._kpi_rate = self._make_kpi_card("平均耗电/小时", "--")
        self._kpi_last_chg = self._make_kpi_card("最近充电时间", "暂无记录")
        self._kpi_drain = self._make_kpi_card("周期累计耗电", "--")
        kpi_grid.addWidget(self._kpi_eta[0], 0, 0)
        kpi_grid.addWidget(self._kpi_rate[0], 0, 1)
        kpi_grid.addWidget(self._kpi_last_chg[0], 1, 0)
        kpi_grid.addWidget(self._kpi_drain[0], 1, 1)
        lay.addLayout(kpi_grid)

        hint_lbl = QLabel("说明：当有效放电样本不足（低于 30 分钟或耗电小于 1%）时，预计续航会显示“数据积累中”，避免误导。")
        hint_lbl.setProperty("role", "hint")
        hint_lbl.setWordWrap(True)
        lay.addWidget(hint_lbl)
        lay.addStretch()
        return page

    def _make_kpi_card(self, title: str, value: str) -> tuple[QFrame, QLabel]:
        card = QFrame()
        card.setObjectName("KpiCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 10, 14, 10)
        cl.setSpacing(3)
        t_lbl = QLabel(title)
        t_lbl.setProperty("role", "kpiLabel")
        v_lbl = QLabel(value)
        v_lbl.setProperty("role", "kpiValue")
        cl.addWidget(t_lbl)
        cl.addWidget(v_lbl)
        return card, v_lbl

    def _set_history_window(self, hours: int) -> None:
        self._history_window_hours = hours
        self._btn_24h.setChecked(hours <= 24)
        self._btn_7d.setChecked(hours > 24)
        self._refresh_history_view()

    def _refresh_history_view(self) -> None:
        if not hasattr(self, "_history_chart"):
            return
        self._history_chart.set_theme(self._config.theme)
        if self._device is None or self._history_store is None:
            self._history_chart.set_data([], self._history_window_hours)
            self._kpi_eta[1].setText("数据积累中")
            self._kpi_rate[1].setText("--")
            self._kpi_last_chg[1].setText("暂无记录")
            self._kpi_drain[1].setText("--")
            return
        summary = self._history_store.summarize(
            self._device.device_id,
            window_hours=self._history_window_hours,
            current_percent=self._device.battery_percent,
            current_status=self._device.status,
        )
        self._history_chart.set_data(summary.samples, self._history_window_hours)
        self._kpi_eta[1].setText(summary.estimated_text)
        self._kpi_rate[1].setText(
            f"{summary.avg_drain_per_hour:.2f}% / 小时" if summary.avg_drain_per_hour is not None else "--"
        )
        self._kpi_last_chg[1].setText(
            summary.last_charged_at.strftime("%m-%d %H:%M") if summary.last_charged_at is not None else "暂无记录"
        )
        self._kpi_drain[1].setText(f"{summary.total_drain_pct:.0f}%" if summary.total_drain_pct > 0 else "0%")

    def _build_info_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page = QWidget()
        self._info_layout = QVBoxLayout(page)
        self._info_layout.setContentsMargins(0, 12, 6, 12)
        self._info_layout.setSpacing(12)

        hdr_bar = QHBoxLayout()
        hdr = QLabel("设备详细档案（包含 VID / PID、电压、固件版本等高级信息）")
        hdr.setProperty("role", "muted")
        hdr_bar.addWidget(hdr)
        hdr_bar.addStretch()
        copy_btn = QPushButton("复制全部信息")
        copy_btn.setProperty("btnRole", "secondary")
        copy_btn.setFixedHeight(34)
        copy_btn.setIcon(render_ui_icon("copy", 14, get_palette(self._config.theme)["text_secondary"]))
        copy_btn.setIconSize(QSize(14, 14))
        copy_btn.clicked.connect(self._copy_device_info)
        hdr_bar.addWidget(copy_btn)
        self._info_layout.addLayout(hdr_bar)

        self._info_sections_host = QWidget()
        self._info_sections_lay = QVBoxLayout(self._info_sections_host)
        self._info_sections_lay.setContentsMargins(0, 0, 0, 0)
        self._info_sections_lay.setSpacing(10)
        self._info_layout.addWidget(self._info_sections_host)

        self._info_table = QTableWidget(0, 2)
        self._info_table.setVisible(False)
        self._info_layout.addWidget(self._info_table)
        self._info_layout.addStretch()
        scroll.setWidget(page)
        return scroll

    def _make_info_group_card(self, title: str, rows: list[tuple[str, str]]) -> QFrame:
        card = QFrame()
        card.setObjectName("ControlSection")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 12, 16, 12)
        cl.setSpacing(8)
        t_lbl = QLabel(title)
        t_lbl.setProperty("role", "sectionTitle")
        cl.addWidget(t_lbl)

        table = QTableWidget(len(rows), 2)
        table.horizontalHeader().setVisible(False)
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        table.setAlternatingRowColors(True)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().setDefaultSectionSize(30)

        fm = QFontMetrics(table.font())
        max_key_w = max((fm.horizontalAdvance(k) for k, _ in rows), default=80)
        table.setColumnWidth(0, max(124, max_key_w + 32))

        for r_idx, (k, v) in enumerate(rows):
            k_item = QTableWidgetItem(k)
            k_item.setForeground(QColor(get_palette(self._config.theme)["text_muted"]))
            table.setItem(r_idx, 0, k_item)
            table.setItem(r_idx, 1, QTableWidgetItem(v))
        table.setFixedHeight(len(rows) * 30 + 4)
        cl.addWidget(table)
        return card

    def _refresh_info_view(self) -> None:
        if not hasattr(self, "_info_sections_lay") or self._device is None:
            return
        dev = self._device
        disp = describe_device_battery(dev, low_threshold=self._config.low_battery_threshold)
        custom_name = self._config.custom_names.get(dev.device_id, "")
        fw = dev.extra.get("firmware_version") or ""
        rssi = dev.extra.get("rssi")

        basic_rows = [
            ("品牌厂商", dev.brand),
            ("设备原始名称", dev.name),
            ("自定义别名", custom_name or "未设置"),
            ("设备分类", dev.category.label),
        ]
        conn_rows = [
            ("连接方式", dev.connection.label),
            ("连接状态", "在线" if dev.is_online else ("休眠中" if disp.is_sleeping else "离线")),
            ("通信协议", dev.protocol or "未知"),
        ]
        if rssi is not None:
            conn_rows.append(("信号强度", f"{rssi} dBm"))

        eta_text = "数据积累中"
        if dev.status.value == "wired_power":
            eta_text = "有线供电"
        elif self._history_store is not None and dev.battery_percent is not None:
            eta_text = self._history_store.summarize(
                dev.device_id,
                window_hours=24,
                current_percent=dev.battery_percent,
                current_status=dev.status,
            ).estimated_text

        battery_rows = [
            ("当前电量", disp.primary_text),
            ("电池状态", disp.status_text),
            ("电池电压", format_voltage(dev.voltage_mv)),
            ("预计剩余续航", eta_text),
            ("最近更新时间", dev.last_updated.strftime("%Y-%m-%d %H:%M:%S")),
        ]
        hw_rows = [
            (
                "VID / PID",
                f"0x{dev.vid:04X} / 0x{dev.pid:04X}"
                if (dev.vid is not None and dev.pid is not None)
                else "未知",
            ),
            ("固件版本", str(fw) if fw else "设备未上报"),
            ("蓝牙 MAC", dev.bt_address or "不适用"),
            ("设备唯一 ID", dev.device_id),
        ]

        while self._info_sections_lay.count() > 0:
            item = self._info_sections_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        for title, rows in (
            ("基本信息", basic_rows),
            ("连接信息", conn_rows),
            ("电池信息", battery_rows),
            ("硬件信息（高级）", hw_rows),
        ):
            self._info_sections_lay.addWidget(self._make_info_group_card(title, rows))

        all_rows = basic_rows + conn_rows + battery_rows + hw_rows
        self._info_table.setRowCount(len(all_rows))
        for r_idx, (k, v) in enumerate(all_rows):
            self._info_table.setItem(r_idx, 0, QTableWidgetItem(k))
            self._info_table.setItem(r_idx, 1, QTableWidgetItem(v))

    def _copy_device_info(self) -> None:
        if self._device is None:
            return
        lines = [
            f"{self._info_table.item(r, 0).text()}: {self._info_table.item(r, 1).text()}"
            for r in range(self._info_table.rowCount())
        ]
        cb = QGuiApplication.clipboard()
        if cb is not None:
            cb.setText("\n".join(lines))

    def update_config(self, config: AppConfig) -> None:
        old_theme = self._config.theme
        self._config = config
        self._refresh_action_icons()
        if self._device is not None:
            self._update_header(self._device)
            if old_theme != config.theme and not self._loading:
                self._render_params()
            self._refresh_history_view()
            self._refresh_info_view()

    def current_device_id(self) -> Optional[str]:
        return self._device.device_id if self._device is not None else None

    def dirty_changes(self) -> dict[str, Any]:
        return {
            k: v
            for k, v in self._draft_values.items()
            if k in self._saved_values and self._saved_values[k] != v
        }

    def has_unsaved_changes(self) -> bool:
        return bool(self.dirty_changes())

    def set_device(self, device: Optional[DeviceInfo], force_reload: bool = False) -> None:
        if device is None:
            self._device = None
            self._params = []
            self._saved_values.clear()
            self._draft_values.clear()
            self._bindings.clear()
            self._set_empty_state()
            return
        changed_id = self._device is None or self._device.device_id != device.device_id
        self._device = device
        self._update_header(device)
        self._refresh_history_view()
        self._refresh_info_view()
        if changed_id or force_reload:
            self._loading = True
            self._saving = False
            self._saved_values.clear()
            self._draft_values.clear()
            self._bindings.clear()
            self._render_loading_state()
            self._update_footer_state()
            self.reload_params_requested.emit(device)

    def set_params(self, device_id: str, params: list[DeviceParam]) -> None:
        if self._device is None or self._device.device_id != device_id:
            return
        self._loading = False
        self._saving = False
        self._params = list(params)
        self._saved_values = {p.key: p.value for p in self._params}
        if self._device.battery_percent is not None:
            self._saved_values["device_low_threshold"] = int(
                self._config.device_low_thresholds.get(self._device.device_id, 0)
            )
        self._draft_values = dict(self._saved_values)
        self._render_params()
        self._update_footer_state()
        self._fade_in_body()

    def discard_changes(self) -> None:
        if not self._saved_values:
            return
        self._draft_values = dict(self._saved_values)
        for key, val in self._saved_values.items():
            binding = self._bindings.get(key)
            if binding is not None:
                binding.sync_widget(val)
        self._update_dirty_indicators()

    def save_changes(self) -> None:
        if self._device is None or self._saving:
            return
        changes = self.dirty_changes()
        if not changes:
            return
        self._saving = True
        self._update_footer_state()
        self.params_save_requested.emit(self._device, changes)

    def on_batch_applied(self, device_id: str, results: list[ControlResult]) -> None:
        if self._device is None or self._device.device_id != device_id:
            return
        self._saving = False
        for res in results:
            if res.ok:
                self._saved_values[res.key] = res.value
                self._draft_values[res.key] = res.value
                binding = self._bindings.get(res.key)
                if binding is not None:
                    binding.sync_widget(res.value)
        self._update_dirty_indicators()

    def _set_empty_state(self) -> None:
        self._header_card.hide()
        self._subtab_bar.hide()
        self._footer.hide()
        self._stack.setCurrentIndex(0)
        self._clear_body()
        card = QFrame()
        card.setObjectName("EmptyCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(24, 54, 24, 54)
        cl.setSpacing(8)
        t1 = QLabel("请选择左侧外设")
        t1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t1.setStyleSheet("font-size: 16px; font-weight: 700;")
        t2 = QLabel("点击任意鼠标、耳机或键盘，即可查看电量、历史趋势并调节参数。")
        t2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t2.setProperty("role", "muted")
        cl.addWidget(t1)
        cl.addWidget(t2)
        self._body_layout.addWidget(card)
        self._body_layout.addStretch()

    def _update_header(self, dev: DeviceInfo) -> None:
        self._header_card.show()
        self._subtab_bar.show()
        self._footer.setVisible(self.has_unsaved_changes() or self._loading or self._saving)
        is_dark = self._config.theme == "dark"
        pal = get_palette(self._config.theme)
        disp = describe_device_battery(dev, low_threshold=self._config.low_battery_threshold)

        custom_ico = self._config.custom_icons.get(dev.device_id, "")
        self._hero_art.setPixmap(
            get_device_illustration_pixmap(dev, width=216, height=168, custom_icon_path=custom_ico)
        )

        display_name = self._config.custom_names.get(dev.device_id, dev.name)
        self._name_lbl.setText(display_name)
        self._name_lbl.setStyleSheet(f"font-size: 27px; font-weight: 800; color: {pal['text']};")

        # Calm single-line status (NO VID/PID/voltage/firmware clutter here!)
        status_word = "已连接" if dev.is_online else ("休眠中" if disp.is_sleeping else "已断开")
        if disp.is_charging:
            status_word = "充电中"
        elif disp.is_wired:
            status_word = "有线供电"
        self._subtitle_lbl.setText(f"{dev.connection.label}  ·  {status_word}")
        self._subtitle_lbl.setStyleSheet(f"font-size: 14px; font-weight: 500; color: {pal['text_muted']};")

        self._hero_seg_icon.set_theme(is_dark)
        self._hero_seg_icon.set_state(dev.battery_percent, dev.status, is_online=dev.is_online)

        if disp.show_bar and dev.battery_percent is not None:
            pct_col = pal["danger"] if disp.is_warning else pal["text"]
            self._hero_pct_lbl.setText(disp.primary_text)
            self._hero_pct_lbl.setStyleSheet(f"font-size: 52px; font-weight: 800; color: {pct_col};")
            self._hero_seg_icon.setVisible(True)
            self._hero_wired_ico.setVisible(False)
        elif disp.is_wired:
            self._hero_pct_lbl.setText("有线")
            self._hero_pct_lbl.setStyleSheet(f"font-size: 38px; font-weight: 800; color: {pal['text']};")
            self._hero_seg_icon.setVisible(False)
            self._hero_wired_ico.setVisible(True)
            self._hero_wired_ico.setPixmap(render_ui_pixmap("plug", 28, pal["accent"]))
        else:
            self._hero_pct_lbl.setText(disp.primary_text)
            self._hero_pct_lbl.setStyleSheet(f"font-size: 32px; font-weight: 800; color: {pal['text_muted']};")
            self._hero_seg_icon.setVisible(False)
            self._hero_wired_ico.setVisible(False)

    def _clear_body(self) -> None:
        self._bindings.clear()
        while self._body_layout.count() > 0:
            item = self._body_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _render_loading_state(self) -> None:
        self._clear_body()
        lbl = QLabel("正在读取设备可调参数...")
        lbl.setProperty("role", "muted")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setContentsMargins(0, 32, 0, 32)
        self._body_layout.addWidget(lbl)
        self._body_layout.addStretch()

    def _render_params(self) -> None:
        """Render clean open horizontal parameter rows separated purely by hairlines."""
        self._clear_body()
        if self._device is None:
            return

        grouped: dict[str, list[DeviceParam]] = defaultdict(list)
        for p in self._params:
            grouped[p.section].append(p)

        for section_title, items in grouped.items():
            # Subtle section label only when multiple groups exist
            if len(grouped) > 1:
                shdr = QLabel(section_title)
                shdr.setProperty("role", "muted")
                shdr.setContentsMargins(2, 16, 0, 4)
                shdr.setStyleSheet("font-size: 11.5px; font-weight: 600;")
                self._body_layout.addWidget(shdr)

            for param in items:
                self._body_layout.addWidget(self._build_param_widget(param))

        # Personalization: per-device low threshold row inline if battery supported
        if self._device.battery_percent is not None:
            self._body_layout.addWidget(self._build_threshold_row(self._device))

        self._body_layout.addStretch()

        for key, val in self._draft_values.items():
            binding = self._bindings.get(key)
            if binding is not None:
                binding.sync_widget(val)
        self._update_dirty_indicators()

    def _set_draft_value(self, key: str, value: Any) -> None:
        self._draft_values[key] = value
        self._update_dirty_indicators()

    def _update_dirty_indicators(self) -> None:
        dirty = self.dirty_changes()
        for key, binding in self._bindings.items():
            is_dirty = key in dirty
            binding.dirty_badge.setVisible(is_dirty)
            if binding.row_frame.property("dirty") != ("true" if is_dirty else "false"):
                binding.row_frame.setProperty("dirty", "true" if is_dirty else "false")
                binding.row_frame.style().unpolish(binding.row_frame)
                binding.row_frame.style().polish(binding.row_frame)
                binding.row_frame.update()
        self._update_footer_state()

    def _update_footer_state(self) -> None:
        if self._device is None:
            self._footer.hide()
            return
        dirty_cnt = len(self.dirty_changes())
        is_dirty = dirty_cnt > 0
        self._footer.setVisible(is_dirty or self._loading or self._saving)

        if self._footer.property("dirty") != ("true" if is_dirty else "false"):
            self._footer.setProperty("dirty", "true" if is_dirty else "false")
            self._footer.style().unpolish(self._footer)
            self._footer.style().polish(self._footer)

        pal = get_palette(self._config.theme)
        if self._loading:
            self._dirty_status_lbl.setText("正在读取参数...")
            self._dirty_status_lbl.setStyleSheet(f"color: {pal['text_muted']}; font-size: 13px;")
            self._discard_btn.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._save_btn.setText("保存更改")
        elif self._saving:
            self._dirty_status_lbl.setText("正在应用到设备...")
            self._dirty_status_lbl.setStyleSheet(f"color: {pal['accent']}; font-size: 13px; font-weight: 600;")
            self._discard_btn.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._save_btn.setText("保存中...")
        elif is_dirty:
            self._dirty_status_lbl.setText(f"已修改 {dirty_cnt} 项")
            self._dirty_status_lbl.setStyleSheet(f"color: {pal['text_muted']}; font-size: 13px; font-weight: 500;")
            self._discard_btn.setEnabled(True)
            self._save_btn.setEnabled(True)
            self._save_btn.setText("保存更改")
        else:
            self._dirty_status_lbl.setText("已与设备同步")
            self._discard_btn.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._save_btn.setText("保存更改")

    def _build_param_widget(self, param: DeviceParam) -> QWidget:
        """Horizontal borderless row: [bold label (left)] | [generous control (right)]."""
        row_frame = QFrame()
        row_frame.setObjectName("ParamRow")
        row_frame.setProperty("dirty", "false")
        outer = QVBoxLayout(row_frame)
        outer.setContentsMargins(2, 13, 2, 13)
        outer.setSpacing(5)

        main_row = QHBoxLayout()
        main_row.setSpacing(20)

        label_col = QVBoxLayout()
        label_col.setSpacing(3)
        label_col.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        lbl = QLabel(param.label)
        lbl.setProperty("role", "paramLabel")
        lbl.setWordWrap(True)
        label_col.addWidget(lbl)
        dirty_badge = QLabel("待保存")
        dirty_badge.setProperty("role", "dirtyBadge")
        dirty_badge.setMaximumWidth(56)
        dirty_badge.setVisible(False)
        label_col.addWidget(dirty_badge, alignment=Qt.AlignmentFlag.AlignLeft)
        label_wrap = QWidget()
        label_wrap.setLayout(label_col)
        label_wrap.setFixedWidth(136)
        main_row.addWidget(label_wrap)

        is_dark = self._config.theme == "dark"
        sync_fn: Callable[[Any], None] = lambda _v: None

        if param.param_type == ParamType.SLIDER:
            step = max(1, int(param.step))
            ctrl_col = QVBoxLayout()
            ctrl_col.setSpacing(8)
            slider_line = QHBoxLayout()
            slider_line.setSpacing(16)

            slider = NoWheelSlider(Qt.Orientation.Horizontal)
            steps_min = int(param.min_val) // step
            steps_max = int(param.max_val) // step
            slider.setRange(steps_min, steps_max)
            slider_line.addWidget(slider, stretch=1)

            stepper = NoWheelSpinBox()
            stepper.setFixedHeight(38)
            stepper.setMinimumWidth(124)
            stepper.setRange(int(param.min_val), int(param.max_val))
            stepper.setSingleStep(step)
            stepper.setSuffix(param.unit)
            slider_line.addWidget(stepper)
            ctrl_col.addLayout(slider_line)

            chip_buttons: list[tuple[QPushButton, Any]] = []

            def _refresh_chips(cur_val: Any) -> None:
                for b, pv in chip_buttons:
                    active = int(pv) == int(cur_val)
                    if b.property("activePreset") != ("true" if active else "false"):
                        b.setProperty("activePreset", "true" if active else "false")
                        b.style().unpolish(b)
                        b.style().polish(b)

            def _apply_slider_ui(val: Any) -> None:
                v_int = max(int(param.min_val), min(int(param.max_val), int(val)))
                slider.blockSignals(True)
                slider.setValue(max(steps_min, min(steps_max, round(v_int / step))))
                slider.blockSignals(False)
                stepper.blockSignals(True)
                stepper.setValue(v_int)
                stepper.blockSignals(False)
                _refresh_chips(v_int)

            def _on_slider(sv: int) -> None:
                actual = sv * step
                stepper.blockSignals(True)
                stepper.setValue(actual)
                stepper.blockSignals(False)
                _refresh_chips(actual)
                self._set_draft_value(param.key, actual)

            def _on_stepper(actual: int) -> None:
                slider.blockSignals(True)
                slider.setValue(max(steps_min, min(steps_max, round(actual / step))))
                slider.blockSignals(False)
                _refresh_chips(actual)
                self._set_draft_value(param.key, int(actual))

            slider.valueChanged.connect(_on_slider)
            stepper.valueChanged.connect(_on_stepper)

            if param.presets:
                prow = QHBoxLayout()
                prow.setSpacing(6)
                for text, pval in param.presets:
                    btn = QPushButton(text)
                    btn.setProperty("presetChip", True)
                    btn.setProperty("activePreset", "false")
                    chip_buttons.append((btn, pval))
                    btn.clicked.connect(
                        lambda _chk, pv=pval: (_apply_slider_ui(pv), self._set_draft_value(param.key, pv))
                    )
                    prow.addWidget(btn)
                prow.addStretch()
                ctrl_col.addLayout(prow)

            _apply_slider_ui(param.value)
            sync_fn = _apply_slider_ui
            main_row.addLayout(ctrl_col, stretch=1)

        elif param.param_type == ParamType.CHOICE:
            seg_bar = QFrame()
            seg_bar.setObjectName("SegmentedBar")
            bl = QHBoxLayout(seg_bar)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.setSpacing(0)
            buttons: list[tuple[QPushButton, Any]] = []
            n = len(param.choices)
            for idx, (text, cval) in enumerate(param.choices):
                btn = QPushButton(text)
                btn.setProperty("segmented", True)
                pos = "only" if n == 1 else ("first" if idx == 0 else ("last" if idx == n - 1 else "mid"))
                btn.setProperty("segPos", pos)
                btn.setCheckable(True)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                buttons.append((btn, cval))
                bl.addWidget(btn, stretch=1)

            def _apply_choice_ui(val: Any) -> None:
                for b, cv in buttons:
                    b.blockSignals(True)
                    b.setChecked(cv == val)
                    b.blockSignals(False)

            for btn, cval in buttons:
                btn.clicked.connect(lambda _chk, v=cval: (_apply_choice_ui(v), self._set_draft_value(param.key, v)))

            _apply_choice_ui(param.value)
            sync_fn = _apply_choice_ui
            main_row.addWidget(seg_bar, stretch=1)

        elif param.param_type == ParamType.TOGGLE:
            sw = AnimatedToggleSwitch()
            sw.set_theme(is_dark)
            sw.setCheckedNoAnim(bool(param.value))
            sw.toggled.connect(lambda chk, k=param.key: self._set_draft_value(k, chk))
            main_row.addStretch()
            main_row.addWidget(sw)
            sync_fn = lambda val: sw.setCheckedNoAnim(bool(val))

        outer.addLayout(main_row)
        if param.hint:
            hl = QLabel(param.hint)
            hl.setProperty("role", "hint")
            hl.setContentsMargins(156, 0, 0, 0)
            hl.setWordWrap(True)
            outer.addWidget(hl)

        self._bindings[param.key] = _ParamRowBinding(
            key=param.key,
            row_frame=row_frame,
            dirty_badge=dirty_badge,
            sync_widget=sync_fn,
        )
        return row_frame

    def _build_threshold_row(self, dev: DeviceInfo) -> QFrame:
        row_frame = QFrame()
        row_frame.setObjectName("ParamRow")
        row_frame.setProperty("dirty", "false")
        trow = QHBoxLayout(row_frame)
        trow.setContentsMargins(2, 12, 2, 12)
        trow.setSpacing(12)

        tlbl = QLabel("低电量提醒")
        tlbl.setProperty("role", "paramLabel")
        dirty_badge = QLabel("待保存")
        dirty_badge.setProperty("role", "dirtyBadge")
        dirty_badge.setVisible(False)

        spin = NoWheelSpinBox()
        spin.setFixedHeight(36)
        spin.setRange(0, 50)
        spin.setSingleStep(5)
        spin.setSpecialValueText(f"跟随全局 ({self._config.low_battery_threshold}%)")
        spin.setSuffix("%")
        spin.setValue(int(self._config.device_low_thresholds.get(dev.device_id, 0)))
        spin.valueChanged.connect(lambda v: self._set_draft_value("device_low_threshold", int(v)))

        trow.addWidget(tlbl)
        trow.addWidget(dirty_badge)
        trow.addStretch()
        trow.addWidget(spin)

        def _sync_thresh(v: Any) -> None:
            spin.blockSignals(True)
            spin.setValue(int(v))
            spin.blockSignals(False)

        self._bindings["device_low_threshold"] = _ParamRowBinding(
            key="device_low_threshold",
            row_frame=row_frame,
            dirty_badge=dirty_badge,
            sync_widget=_sync_thresh,
        )
        return row_frame

    def _on_reload_clicked(self) -> None:
        if self._device is None:
            return
        if self.has_unsaved_changes():
            self.reload_params_requested.emit(self._device)
            return
        self.begin_reload()

    def begin_reload(self) -> None:
        if self._device is None:
            return
        self._loading = True
        self._saving = False
        self._render_loading_state()
        self._update_footer_state()
        self.reload_params_requested.emit(self._device)

    def _on_rename_clicked(self) -> None:
        if self._device is not None:
            cur = self._config.custom_names.get(self._device.device_id, self._device.name)
            self.rename_requested.emit(self._device.device_id, cur)

    def _on_change_icon_clicked(self) -> None:
        if self._device is not None:
            self.change_icon_requested.emit(self._device.device_id)

    def _fade_in_body(self) -> None:
        eff = QGraphicsOpacityEffect(self._body)
        eff.setOpacity(0.0)
        self._body.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(180)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda: self._body.setGraphicsEffect(None))
        anim.start()
