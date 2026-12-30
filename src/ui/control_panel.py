"""Right-hand interactive device detail & draft-staged parameter control panel."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Optional

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFontMetrics, QGuiApplication
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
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
from src.models import DeviceCategory, DeviceInfo
from src.ui.brand_assets import get_brand_logo_pixmap, get_device_visual_pixmap
from src.ui.history_chart import BatteryHistoryChart
from src.ui.icons import battery_color, connection_color, render_ui_icon, render_ui_pixmap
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
    """Displays selected device gauge, brand artwork, and staged draft/apply parameter controls."""

    param_apply_requested = pyqtSignal(object, str, object)  # legacy compatibility
    params_save_requested = pyqtSignal(object, dict)  # (DeviceInfo, dict[key, value])
    reload_params_requested = pyqtSignal(object)  # DeviceInfo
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
        root.setSpacing(10)

        # Hero device header card (v3.2.0 Indigo-Blue layout)
        self._header_card = QFrame()
        self._header_card.setObjectName("HeroDeviceCard")
        hl = QHBoxLayout(self._header_card)
        hl.setContentsMargins(18, 16, 18, 16)
        hl.setSpacing(16)

        self._hero_art = QLabel()
        self._hero_art.setObjectName("DeviceArtBox")
        self._hero_art.setFixedSize(76, 76)
        self._hero_art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hl.addWidget(self._hero_art)

        info_col = QVBoxLayout()
        info_col.setSpacing(6)

        top_name_row = QHBoxLayout()
        top_name_row.setSpacing(8)
        self._art_lbl = QLabel()
        self._art_lbl.setFixedSize(18, 18)
        self._art_lbl.setVisible(False)
        top_name_row.addWidget(self._art_lbl)

        self._name_lbl = QLabel("请选择左侧外设")
        self._name_lbl.setStyleSheet("font-size: 19px; font-weight: 800;")
        top_name_row.addWidget(self._name_lbl, stretch=1)

        self._brand_ico_lbl = QLabel()
        self._brand_ico_lbl.setFixedSize(22, 22)
        self._brand_ico_lbl.setVisible(False)
        top_name_row.addWidget(self._brand_ico_lbl)
        info_col.addLayout(top_name_row)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(6)
        self._brand_badge = QLabel("-")
        self._brand_badge.setProperty("badge", "brand")
        self._conn_badge = QLabel("-")
        self._proto_badge = QLabel("")
        self._proto_badge.setProperty("role", "muted")
        badge_row.addWidget(self._brand_badge)
        badge_row.addWidget(self._conn_badge)
        badge_row.addWidget(self._proto_badge)
        badge_row.addStretch()
        info_col.addLayout(badge_row)

        self._meta_lbl = QLabel("")
        self._meta_lbl.setProperty("role", "muted")
        info_col.addWidget(self._meta_lbl)

        action_row = QHBoxLayout()
        action_row.setSpacing(6)
        self._reload_btn = QPushButton("读取参数")
        self._reload_btn.setProperty("btnRole", "secondary")
        self._reload_btn.setIconSize(QSize(16, 16))
        self._reload_btn.clicked.connect(self._on_reload_clicked)

        self._rename_btn = QPushButton("重命名")
        self._rename_btn.setProperty("btnRole", "secondary")
        self._rename_btn.setIconSize(QSize(16, 16))
        self._rename_btn.clicked.connect(self._on_rename_clicked)

        self._icon_btn = QPushButton("更换图标")
        self._icon_btn.setProperty("btnRole", "secondary")
        self._icon_btn.setIconSize(QSize(16, 16))
        self._icon_btn.clicked.connect(self._on_change_icon_clicked)

        self._pin_btn = QPushButton("置顶托盘")
        self._pin_btn.setObjectName("PinButton")
        self._pin_btn.setCheckable(True)
        self._pin_btn.setFixedHeight(40)
        self._pin_btn.setIconSize(QSize(16, 16))
        self._pin_btn.clicked.connect(self._on_pin_clicked)

        action_row.addWidget(self._reload_btn)
        action_row.addWidget(self._rename_btn)
        action_row.addWidget(self._icon_btn)
        action_row.addWidget(self._pin_btn)
        action_row.addStretch()
        info_col.addLayout(action_row)

        hl.addLayout(info_col, stretch=1)

        # Right hero battery readout matching PBM-UI-v32
        bat_col = QVBoxLayout()
        bat_col.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        bat_col.setSpacing(5)
        self._hero_pct_lbl = QLabel("--")
        self._hero_pct_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        bat_col.addWidget(self._hero_pct_lbl)

        seg_row = QHBoxLayout()
        seg_row.setAlignment(Qt.AlignmentFlag.AlignRight)
        seg_row.setSpacing(6)
        self._hero_seg_icon = SegmentedBatteryIcon(width=46, height=22)
        seg_row.addWidget(self._hero_seg_icon)
        bat_col.addLayout(seg_row)

        self._hero_status_lbl = QLabel("")
        self._hero_status_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        bat_col.addWidget(self._hero_status_lbl)

        hl.addLayout(bat_col)
        root.addWidget(self._header_card)

        # Sub-tab navigation bar (Controls | Battery History | Device Info)
        self._subtab_bar = QFrame()
        self._subtab_bar.setObjectName("SubTabBar")
        st_lay = QHBoxLayout(self._subtab_bar)
        st_lay.setContentsMargins(4, 0, 4, 0)
        st_lay.setSpacing(6)
        self._subtab_btns: list[QPushButton] = []
        for idx, (lbl, ico_name) in enumerate(
            (
                (" 参数控制", "sliders"),
                (" 电量历史", "history"),
                (" 设备信息", "info"),
            )
        ):
            btn = QPushButton(lbl)
            btn.setProperty("subTab", True)
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setIconSize(QSize(14, 14))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("_ico_name", ico_name)
            btn.clicked.connect(lambda _chk, i=idx: self._switch_subtab(i))
            st_lay.addWidget(btn)
            self._subtab_btns.append(btn)
        st_lay.addStretch()
        root.addWidget(self._subtab_bar)

        self._stack = QStackedWidget()

        # Page 0: Scrollable controls body
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._body = QWidget()
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(0, 0, 2, 8)
        self._body_layout.setSpacing(10)
        self._body_layout.addStretch()

        self._scroll.setWidget(self._body)
        self._stack.addWidget(self._scroll)

        # Page 1: Battery history & runtime analytics
        self._history_page = self._build_history_page()
        self._stack.addWidget(self._history_page)

        # Page 2: Complete device info table
        self._info_page = self._build_info_page()
        self._stack.addWidget(self._info_page)

        root.addWidget(self._stack, stretch=1)

        # Sticky auto-hidden action footer (only visible when dirty, loading, or saving)
        self._footer = QFrame()
        self._footer.setObjectName("StickyActionFooter")
        self._footer.setProperty("dirty", "false")
        fl = QHBoxLayout(self._footer)
        fl.setContentsMargins(16, 10, 14, 10)
        fl.setSpacing(10)

        self._dirty_status_lbl = QLabel("已与设备同步")
        self._dirty_status_lbl.setProperty("role", "muted")
        fl.addWidget(self._dirty_status_lbl, stretch=1)

        self._discard_btn = QPushButton("撤销")
        self._discard_btn.setProperty("btnRole", "secondary")
        self._discard_btn.setIconSize(QSize(16, 16))
        self._discard_btn.clicked.connect(self.discard_changes)
        fl.addWidget(self._discard_btn)

        self._save_btn = QPushButton("保存更改")
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.setIconSize(QSize(16, 16))
        self._save_btn.clicked.connect(self.save_changes)
        fl.addWidget(self._save_btn)

        self._footer.hide()
        root.addWidget(self._footer)
        self._refresh_action_icons()
        self._set_empty_state()

    def _refresh_action_icons(self) -> None:
        pal = get_palette(self._config.theme)
        ic_sec = pal["text_secondary"]
        ic_muted = pal["text_muted"]
        self._reload_btn.setIcon(render_ui_icon("refresh", 16, ic_sec))
        self._rename_btn.setIcon(render_ui_icon("rename", 16, ic_sec))
        self._icon_btn.setIcon(render_ui_icon("image", 16, ic_sec))
        self._discard_btn.setIcon(
            render_ui_icon("undo", 16, ic_sec if self._discard_btn.isEnabled() else ic_muted)
        )
        self._save_btn.setIcon(
            render_ui_icon("save", 16, "#FFFFFF" if self._save_btn.isEnabled() else ic_muted)
        )
        if hasattr(self, "_subtab_btns"):
            for btn in self._subtab_btns:
                ico = btn.property("_ico_name")
                col = pal["accent"] if btn.isChecked() else pal["text_muted"]
                btn.setIcon(render_ui_icon(str(ico), 14, col))

    def _switch_subtab(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        for i, btn in enumerate(self._subtab_btns):
            btn.blockSignals(True)
            btn.setChecked(i == index)
            btn.blockSignals(False)
        self._refresh_action_icons()
        if index == 1:
            self._refresh_history_view()
        elif index == 2:
            self._refresh_info_view()
        # Auto-hide footer when clean and idle
        if self._device is not None:
            self._footer.setVisible(self.has_unsaved_changes() or self._loading or self._saving)

    def _build_history_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 2, 2, 8)
        lay.setSpacing(10)

        sec = QFrame()
        sec.setObjectName("ControlSection")
        sl = QVBoxLayout(sec)
        sl.setContentsMargins(16, 13, 16, 14)
        sl.setSpacing(10)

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
            lg.setStyleSheet(f"color: {col_hex}; font-size: 10.5px; font-weight: 600; margin-left: 6px;")
            top_row.addWidget(lg)
        top_row.addStretch()

        seg = QFrame()
        seg.setObjectName("SegmentedGroup")
        seg_l = QHBoxLayout(seg)
        seg_l.setContentsMargins(3, 3, 3, 3)
        seg_l.setSpacing(3)
        self._btn_24h = QPushButton("24 小时")
        self._btn_24h.setProperty("segmented", True)
        self._btn_24h.setCheckable(True)
        self._btn_24h.setChecked(True)
        self._btn_24h.clicked.connect(lambda: self._set_history_window(24))
        self._btn_7d = QPushButton("7 天")
        self._btn_7d.setProperty("segmented", True)
        self._btn_7d.setCheckable(True)
        self._btn_7d.clicked.connect(lambda: self._set_history_window(24 * 7))
        seg_l.addWidget(self._btn_24h)
        seg_l.addWidget(self._btn_7d)
        top_row.addWidget(seg)
        sl.addLayout(top_row)

        self._history_chart = BatteryHistoryChart()
        self._history_chart.set_theme(self._config.theme)
        sl.addWidget(self._history_chart)

        # KPI stat cards row
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(8)
        self._kpi_eta = self._make_kpi_card("预计剩余续航", "数据积累中")
        self._kpi_rate = self._make_kpi_card("平均耗电/小时", "--")
        self._kpi_last_chg = self._make_kpi_card("最近充电时间", "暂无记录")
        self._kpi_drain = self._make_kpi_card("周期累计耗电", "--")
        kpi_grid.addWidget(self._kpi_eta[0], 0, 0)
        kpi_grid.addWidget(self._kpi_rate[0], 0, 1)
        kpi_grid.addWidget(self._kpi_last_chg[0], 1, 0)
        kpi_grid.addWidget(self._kpi_drain[0], 1, 1)
        sl.addLayout(kpi_grid)

        hint_lbl = QLabel("说明：当有效放电样本不足（低于 30 分钟或耗电小于 1%）时，预计续航会显示“数据积累中”，避免产生误导。")
        hint_lbl.setProperty("role", "hint")
        hint_lbl.setWordWrap(True)
        sl.addWidget(hint_lbl)

        lay.addWidget(sec)
        lay.addStretch()
        return page

    def _make_kpi_card(self, title: str, value: str) -> tuple[QFrame, QLabel]:
        card = QFrame()
        card.setObjectName("KpiCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 9, 12, 9)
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
            f"{summary.avg_drain_per_hour:.2f}% / 小时"
            if summary.avg_drain_per_hour is not None
            else "--"
        )
        self._kpi_last_chg[1].setText(
            summary.last_charged_at.strftime("%m-%d %H:%M")
            if summary.last_charged_at is not None
            else "暂无记录"
        )
        self._kpi_drain[1].setText(
            f"{summary.total_drain_pct:.0f}%" if summary.total_drain_pct > 0 else "0%"
        )

    def _build_info_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page = QWidget()
        self._info_layout = QVBoxLayout(page)
        self._info_layout.setContentsMargins(0, 2, 6, 10)
        self._info_layout.setSpacing(10)

        hdr_bar = QHBoxLayout()
        hdr = QLabel("设备详细档案")
        hdr.setProperty("role", "sectionTitle")
        hdr_bar.addWidget(hdr)
        hdr_bar.addStretch()
        copy_btn = QPushButton("复制全部信息")
        copy_btn.setProperty("btnRole", "secondary")
        copy_btn.setFixedHeight(32)
        copy_btn.setIcon(render_ui_icon("copy", 14, get_palette(self._config.theme)["text_secondary"]))
        copy_btn.setIconSize(QSize(14, 14))
        copy_btn.clicked.connect(self._copy_device_info)
        hdr_bar.addWidget(copy_btn)
        self._info_layout.addLayout(hdr_bar)

        # Keep a consolidated QTableWidget attribute for API/test compatibility plus grouped sections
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
        key_col_w = max(124, max_key_w + 32)
        table.setColumnWidth(0, key_col_w)

        for r_idx, (k, v) in enumerate(rows):
            k_item = QTableWidgetItem(k)
            k_item.setForeground(QColor(get_palette(self._config.theme)["text_muted"]))
            v_item = QTableWidgetItem(v)
            table.setItem(r_idx, 0, k_item)
            table.setItem(r_idx, 1, v_item)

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

        basic_rows: list[tuple[str, str]] = [
            ("品牌厂商", dev.brand),
            ("设备原始名称", dev.name),
            ("自定义别名", custom_name or "未设置"),
            ("设备分类", dev.category.label),
        ]
        conn_rows: list[tuple[str, str]] = [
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
            summary = self._history_store.summarize(
                dev.device_id,
                window_hours=24,
                current_percent=dev.battery_percent,
                current_status=dev.status,
            )
            eta_text = summary.estimated_text
        battery_rows: list[tuple[str, str]] = [
            ("当前电量", disp.primary_text),
            ("电池状态", disp.status_text),
            ("电池电压", format_voltage(dev.voltage_mv)),
            ("预计剩余续航", eta_text),
            ("最近更新时间", dev.last_updated.strftime("%Y-%m-%d %H:%M:%S")),
        ]
        hw_rows: list[tuple[str, str]] = [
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

        # Clear old grouped cards immediately from widget tree before rebuilding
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

        # Keep hidden flat summary table synced for backwards compatibility & clipboard copy
        all_rows = basic_rows + conn_rows + battery_rows + hw_rows
        self._info_table.setRowCount(len(all_rows))
        for r_idx, (k, v) in enumerate(all_rows):
            self._info_table.setItem(r_idx, 0, QTableWidgetItem(k))
            self._info_table.setItem(r_idx, 1, QTableWidgetItem(v))

    def _copy_device_info(self) -> None:
        if self._device is None:
            return
        lines: list[str] = []
        for r in range(self._info_table.rowCount()):
            k = self._info_table.item(r, 0).text()
            v = self._info_table.item(r, 1).text()
            lines.append(f"{k}: {v}")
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
        self._update_header(device, animate_gauge=not changed_id)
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
        cl.setContentsMargins(24, 48, 24, 48)
        cl.setSpacing(8)
        t1 = QLabel("设备详情与参数控制")
        t1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t1.setStyleSheet("font-size: 15px; font-weight: 700;")
        t2 = QLabel(
            "在左侧点击任意鼠标、耳机或键盘卡片，\n"
            "即可查看高清品牌详情并调节 DPI、回报率、EQ 音效、休眠及系统手感参数。"
        )
        t2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t2.setWordWrap(True)
        t2.setProperty("role", "muted")
        cl.addWidget(t1)
        cl.addWidget(t2)
        self._body_layout.addWidget(card)
        self._body_layout.addStretch()

    def _update_header(self, dev: DeviceInfo, animate_gauge: bool = True) -> None:
        del animate_gauge
        self._header_card.show()
        self._subtab_bar.show()
        self._footer.setVisible(self.has_unsaved_changes() or self._loading or self._saving)
        is_dark = self._config.theme == "dark"
        pal = get_palette(self._config.theme)
        disp = describe_device_battery(dev, low_threshold=self._config.low_battery_threshold)
        accent = (
            QColor(pal["danger"])
            if disp.is_warning
            else (
                QColor(pal["text_muted"])
                if (disp.is_unknown or disp.is_offline)
                else battery_color(dev.battery_percent, dev.status)
            )
        )

        custom_ico = self._config.custom_icons.get(dev.device_id, "")
        self._hero_art.setPixmap(
            get_device_visual_pixmap(dev, size=62, custom_icon_path=custom_ico, is_dark=is_dark)
        )

        self._hero_pct_lbl.setText(disp.primary_text)
        pct_sz = 32 if disp.show_bar else (18 if len(disp.primary_text) >= 4 else 22)
        self._hero_pct_lbl.setStyleSheet(
            f"font-size: {pct_sz}px; font-weight: 800; color: {accent.name()};"
        )
        self._hero_seg_icon.set_theme(is_dark)
        self._hero_seg_icon.set_state(dev.battery_percent, dev.status, is_online=dev.is_online)
        self._hero_seg_icon.setVisible(not disp.is_unknown)
        self._hero_status_lbl.setText(disp.status_text)
        self._hero_status_lbl.setStyleSheet(
            f"font-size: 11.5px; font-weight: 600; color: {accent.name()};"
        )

        display_name = self._config.custom_names.get(dev.device_id, dev.name)
        self._name_lbl.setText(display_name)
        cat_icon = {
            DeviceCategory.MOUSE: "mouse",
            DeviceCategory.HEADSET: "headset",
            DeviceCategory.KEYBOARD: "keyboard",
        }.get(dev.category, "all_devices")
        self._art_lbl.setPixmap(render_ui_pixmap(cat_icon, 18, pal["accent"]))
        self._brand_ico_lbl.setPixmap(get_brand_logo_pixmap(dev.brand, size=22))

        self._brand_badge.setText(dev.brand)
        ccol = connection_color(dev.connection)
        pill_bg = QColor(ccol.red(), ccol.green(), ccol.blue(), 34 if is_dark else 26)
        pill_bd = QColor(ccol.red(), ccol.green(), ccol.blue(), 110 if is_dark else 90)
        pill_fg = ccol.lighter(135).name() if is_dark else ccol.darker(115).name()
        self._conn_badge.setText(dev.connection.label)
        self._conn_badge.setStyleSheet(
            f"background-color: rgba({pill_bg.red()}, {pill_bg.green()}, {pill_bg.blue()}, {pill_bg.alpha()}); "
            f"color: {pill_fg}; "
            f"border: 1px solid rgba({pill_bd.red()}, {pill_bd.green()}, {pill_bd.blue()}, {pill_bd.alpha()}); "
            "border-radius: 6px; padding: 1px 8px; font-size: 11px; font-weight: 600;"
        )
        self._proto_badge.setText(dev.protocol or "")

        meta_parts: list[str] = [f"类别：{dev.category.label}"]
        if dev.vid is not None and dev.pid is not None:
            meta_parts.append(f"VID/PID：{dev.vid:04X}:{dev.pid:04X}")
        if dev.voltage_mv:
            meta_parts.append(f"电压：{dev.voltage_mv} mV")
        fw = dev.extra.get("firmware_version")
        if fw:
            meta_parts.append(f"固件：{fw}")
        meta_parts.append(f"更新：{dev.last_updated.strftime('%H:%M:%S')}")
        self._meta_lbl.setText("  ·  ".join(meta_parts))

        disp = describe_device_battery(dev, low_threshold=self._config.low_battery_threshold)
        self._pin_btn.setVisible(disp.show_pin)
        is_pinned = (
            self._config.tray_mode == "pinned"
            and self._config.pinned_device_id == dev.device_id
        )
        self._pin_btn.blockSignals(True)
        self._pin_btn.setChecked(is_pinned)
        self._pin_btn.setText("已置顶" if is_pinned else "置顶托盘")
        pin_col = pal["accent"] if is_pinned else pal["text_secondary"]
        self._pin_btn.setIcon(render_ui_icon("pin_filled" if is_pinned else "pin", 16, pin_col))
        self._pin_btn.blockSignals(False)

    def _clear_body(self) -> None:
        self._bindings.clear()
        while self._body_layout.count() > 0:
            item = self._body_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _render_loading_state(self) -> None:
        self._clear_body()
        box = QFrame()
        box.setObjectName("ControlSection")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(16, 20, 16, 20)
        lbl = QLabel("正在读取设备硬件与系统可调参数...")
        lbl.setProperty("role", "muted")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bl.addWidget(lbl)
        self._body_layout.addWidget(box)
        self._body_layout.addStretch()

    def _render_params(self) -> None:
        self._clear_body()
        if self._device is None:
            return

        grouped: dict[str, list[DeviceParam]] = defaultdict(list)
        for p in self._params:
            grouped[p.section].append(p)

        for section_title, items in grouped.items():
            sec = QFrame()
            sec.setObjectName("ControlSection")
            sl = QVBoxLayout(sec)
            sl.setContentsMargins(16, 13, 16, 14)
            sl.setSpacing(10)

            hdr = QLabel(section_title)
            hdr.setProperty("role", "sectionTitle")
            sl.addWidget(hdr)

            for param in items:
                sl.addWidget(self._build_param_widget(param))

            self._body_layout.addWidget(sec)

        self._body_layout.addWidget(self._build_personalization_section(self._device))
        self._body_layout.addStretch()

        # Re-sync any uncommitted draft edits after theme switch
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
        should_show = is_dirty or self._loading or self._saving
        self._footer.setVisible(should_show)

        if self._footer.property("dirty") != ("true" if is_dirty else "false"):
            self._footer.setProperty("dirty", "true" if is_dirty else "false")
            self._footer.style().unpolish(self._footer)
            self._footer.style().polish(self._footer)

        if self._loading:
            self._dirty_status_lbl.setText("正在读取参数...")
            self._discard_btn.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._save_btn.setText("保存更改")
        elif self._saving:
            self._dirty_status_lbl.setText("正在写入硬件与系统设置...")
            self._discard_btn.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._save_btn.setText("正在保存...")
        elif is_dirty:
            self._dirty_status_lbl.setText(f"已修改 {dirty_cnt} 项")
            self._discard_btn.setEnabled(True)
            self._save_btn.setEnabled(True)
            self._save_btn.setText("保存更改")
        else:
            self._dirty_status_lbl.setText("已与设备同步")
            self._discard_btn.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._save_btn.setText("保存更改")

        self._refresh_action_icons()

    def _build_param_widget(self, param: DeviceParam) -> QWidget:
        row_frame = QFrame()
        row_frame.setObjectName("ParamRow")
        row_frame.setProperty("dirty", "false")
        vl = QVBoxLayout(row_frame)
        vl.setContentsMargins(10, 8, 10, 8)
        vl.setSpacing(6)

        dirty_badge = QLabel("待保存")
        dirty_badge.setProperty("role", "dirtyBadge")
        dirty_badge.setVisible(False)

        is_dark = self._config.theme != "light"

        def _make_title_row(extra_right: Optional[QWidget] = None) -> QHBoxLayout:
            tr = QHBoxLayout()
            tr.setSpacing(6)
            lbl = QLabel(param.label)
            lbl.setProperty("role", "paramLabel")
            tr.addWidget(lbl)
            if not param.readable:
                ro_badge = QLabel("仅写入 · 记忆上次值")
                ro_badge.setProperty("role", "readonlyHintBadge")
                tr.addWidget(ro_badge)
            tr.addWidget(dirty_badge)
            tr.addStretch()
            if extra_right is not None:
                tr.addWidget(extra_right)
            return tr

        sync_fn: Callable[[Any], None] = lambda _v: None

        if param.param_type == ParamType.SLIDER:
            step = max(1, int(param.step))
            val_lbl = QLabel(f"{param.value}{param.unit}")
            val_lbl.setProperty("role", "valueLabel")
            vl.addLayout(_make_title_row(val_lbl))

            slider_row = QHBoxLayout()
            slider_row.setSpacing(12)

            slider = NoWheelSlider(Qt.Orientation.Horizontal)
            steps_min = int(param.min_val) // step
            steps_max = int(param.max_val) // step
            slider.setRange(steps_min, steps_max)
            slider_row.addWidget(slider, stretch=1)

            stepper = NoWheelSpinBox()
            stepper.setRange(int(param.min_val), int(param.max_val))
            stepper.setSingleStep(step)
            stepper.setSuffix(param.unit)
            slider_row.addWidget(stepper)
            vl.addLayout(slider_row)

            chip_buttons: list[tuple[QPushButton, Any]] = []

            def _refresh_preset_chips(cur_val: Any) -> None:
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
                val_lbl.setText(f"{v_int}{param.unit}")
                _refresh_preset_chips(v_int)

            def _on_slider_changed(sv: int) -> None:
                actual = sv * step
                stepper.blockSignals(True)
                stepper.setValue(actual)
                stepper.blockSignals(False)
                val_lbl.setText(f"{actual}{param.unit}")
                _refresh_preset_chips(actual)
                self._set_draft_value(param.key, actual)

            def _on_stepper_changed(actual: int) -> None:
                slider.blockSignals(True)
                slider.setValue(max(steps_min, min(steps_max, round(actual / step))))
                slider.blockSignals(False)
                val_lbl.setText(f"{actual}{param.unit}")
                _refresh_preset_chips(actual)
                self._set_draft_value(param.key, int(actual))

            slider.valueChanged.connect(_on_slider_changed)
            stepper.valueChanged.connect(_on_stepper_changed)

            if param.presets:
                prow = QHBoxLayout()
                prow.setSpacing(6)
                for text, pval in param.presets:
                    btn = QPushButton(text)
                    btn.setProperty("presetChip", True)
                    btn.setProperty("activePreset", "false")
                    chip_buttons.append((btn, pval))
                    btn.clicked.connect(
                        lambda _chk, pv=pval: (
                            _apply_slider_ui(pv),
                            self._set_draft_value(param.key, pv),
                        )
                    )
                    prow.addWidget(btn)
                prow.addStretch()
                vl.addLayout(prow)

            _apply_slider_ui(param.value)
            sync_fn = _apply_slider_ui

        elif param.param_type == ParamType.CHOICE:
            vl.addLayout(_make_title_row())
            seg_wrap = QFrame()
            seg_wrap.setObjectName("SegmentedGroup")
            brow = QHBoxLayout(seg_wrap)
            brow.setContentsMargins(3, 3, 3, 3)
            brow.setSpacing(3)
            buttons: list[tuple[QPushButton, Any]] = []
            for text, cval in param.choices:
                btn = QPushButton(text)
                btn.setProperty("segmented", True)
                btn.setCheckable(True)
                buttons.append((btn, cval))
                brow.addWidget(btn)

            def _apply_choice_ui(val: Any) -> None:
                for b, cv in buttons:
                    b.blockSignals(True)
                    b.setChecked(cv == val)
                    b.blockSignals(False)

            def _on_choice_click(chosen_val: Any) -> None:
                _apply_choice_ui(chosen_val)
                self._set_draft_value(param.key, chosen_val)

            for btn, cval in buttons:
                btn.clicked.connect(lambda _chk, v=cval: _on_choice_click(v))

            row_outer = QHBoxLayout()
            row_outer.setContentsMargins(0, 0, 0, 0)
            row_outer.addWidget(seg_wrap)
            row_outer.addStretch()
            vl.addLayout(row_outer)
            _apply_choice_ui(param.value)
            sync_fn = _apply_choice_ui

        elif param.param_type == ParamType.TOGGLE:
            sw = AnimatedToggleSwitch()
            sw.set_theme(is_dark)
            sw.setCheckedNoAnim(bool(param.value))
            sw.toggled.connect(lambda chk, k=param.key: self._set_draft_value(k, chk))
            vl.addLayout(_make_title_row(sw))

            def _apply_toggle_ui(val: Any) -> None:
                sw.setCheckedNoAnim(bool(val))

            sync_fn = _apply_toggle_ui

        if param.hint:
            hint_lbl = QLabel(param.hint)
            hint_lbl.setProperty("role", "hint")
            hint_lbl.setWordWrap(True)
            vl.addWidget(hint_lbl)

        self._bindings[param.key] = _ParamRowBinding(
            key=param.key,
            row_frame=row_frame,
            dirty_badge=dirty_badge,
            sync_widget=sync_fn,
        )
        return row_frame

    def _build_personalization_section(self, dev: DeviceInfo) -> QFrame:
        sec = QFrame()
        sec.setObjectName("ControlSection")
        sl = QVBoxLayout(sec)
        sl.setContentsMargins(16, 13, 16, 14)
        sl.setSpacing(10)

        hdr = QLabel("监控与个性化")
        hdr.setProperty("role", "sectionTitle")
        sl.addWidget(hdr)

        pal = get_palette(self._config.theme)
        ic_sec = pal["text_secondary"]

        if dev.battery_percent is not None:
            row_frame = QFrame()
            row_frame.setObjectName("ParamRow")
            row_frame.setProperty("dirty", "false")
            trow = QHBoxLayout(row_frame)
            trow.setContentsMargins(10, 6, 10, 6)
            trow.setSpacing(8)

            tlbl = QLabel("单设备低电量提醒阈值")
            tlbl.setProperty("role", "paramLabel")
            dirty_badge = QLabel("待保存")
            dirty_badge.setProperty("role", "dirtyBadge")
            dirty_badge.setVisible(False)

            spin = NoWheelSpinBox()
            spin.setRange(0, 50)
            spin.setSingleStep(5)
            spin.setSpecialValueText(f"跟随全局 ({self._config.low_battery_threshold}%)")
            spin.setSuffix("%")
            cur_val = int(self._config.device_low_thresholds.get(dev.device_id, 0))
            spin.setValue(cur_val)
            spin.valueChanged.connect(lambda v: self._set_draft_value("device_low_threshold", int(v)))

            trow.addWidget(tlbl)
            trow.addWidget(dirty_badge)
            trow.addStretch()
            trow.addWidget(spin)
            sl.addWidget(row_frame)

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

        icon_row = QHBoxLayout()
        icon_row.setContentsMargins(10, 4, 10, 2)
        icon_row.setSpacing(8)
        icon_lbl = QLabel("设备展示图标")
        icon_lbl.setProperty("role", "paramLabel")
        pick_btn = QPushButton("选择本地图片...")
        pick_btn.setProperty("btnRole", "secondary")
        pick_btn.setIcon(render_ui_icon("folder", 16, ic_sec))
        pick_btn.setIconSize(QSize(16, 16))
        pick_btn.clicked.connect(lambda: self.change_icon_requested.emit(dev.device_id))
        icon_row.addWidget(icon_lbl)
        icon_row.addStretch()
        icon_row.addWidget(pick_btn)
        if dev.device_id in self._config.custom_icons:
            rst_btn = QPushButton("恢复默认")
            rst_btn.setProperty("btnRole", "secondary")
            rst_btn.setIcon(render_ui_icon("undo", 16, ic_sec))
            rst_btn.setIconSize(QSize(16, 16))
            rst_btn.clicked.connect(lambda: self.reset_icon_requested.emit(dev.device_id))
            icon_row.addWidget(rst_btn)
        sl.addLayout(icon_row)

        return sec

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

    def _on_pin_clicked(self, checked: bool) -> None:
        if self._device is not None:
            self.pin_toggled.emit(self._device.device_id, checked)

    def _fade_in_body(self) -> None:
        eff = QGraphicsOpacityEffect(self._body)
        eff.setOpacity(0.0)
        self._body.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(200)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda: self._body.setGraphicsEffect(None))
        anim.start()
