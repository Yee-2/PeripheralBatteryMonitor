"""Right-hand interactive device detail & draft-staged parameter control panel."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Optional

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.config import AppConfig
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.models import DeviceCategory, DeviceInfo
from src.ui.brand_assets import get_brand_logo_pixmap
from src.ui.icons import connection_color, render_ui_icon, render_ui_pixmap
from src.ui.theme import get_palette
from src.ui.widgets_animated import (
    AnimatedToggleSwitch,
    CircularBatteryGauge,
    NoWheelSlider,
    NoWheelSpinBox,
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

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._device: Optional[DeviceInfo] = None
        self._params: list[DeviceParam] = []
        self._saved_values: dict[str, Any] = {}
        self._draft_values: dict[str, Any] = {}
        self._bindings: dict[str, _ParamRowBinding] = {}
        self._loading = False
        self._saving = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # Header summary card
        self._header_card = QFrame()
        self._header_card.setObjectName("DetailHeaderCard")
        hl = QHBoxLayout(self._header_card)
        hl.setContentsMargins(16, 14, 16, 14)
        hl.setSpacing(14)

        self._gauge = CircularBatteryGauge(size=96, stroke_width=8.0)
        hl.addWidget(self._gauge)

        info_col = QVBoxLayout()
        info_col.setSpacing(6)

        top_name_row = QHBoxLayout()
        top_name_row.setSpacing(8)
        self._art_lbl = QLabel()
        self._art_lbl.setFixedSize(20, 20)
        top_name_row.addWidget(self._art_lbl)

        self._name_lbl = QLabel("请选择左侧外设")
        self._name_lbl.setStyleSheet("font-size: 16px; font-weight: 700;")
        top_name_row.addWidget(self._name_lbl, stretch=1)

        self._brand_ico_lbl = QLabel()
        self._brand_ico_lbl.setFixedSize(24, 24)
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
        self._pin_btn.setIconSize(QSize(16, 16))
        self._pin_btn.clicked.connect(self._on_pin_clicked)

        action_row.addWidget(self._reload_btn)
        action_row.addWidget(self._rename_btn)
        action_row.addWidget(self._icon_btn)
        action_row.addWidget(self._pin_btn)
        action_row.addStretch()
        info_col.addLayout(action_row)

        hl.addLayout(info_col, stretch=1)
        root.addWidget(self._header_card)

        # Scrollable controls body
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._body = QWidget()
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(0, 0, 2, 8)
        self._body_layout.setSpacing(10)
        self._body_layout.addStretch()

        self._scroll.setWidget(self._body)
        root.addWidget(self._scroll, stretch=1)

        # Sticky bottom action footer (outside QScrollArea)
        self._footer = QFrame()
        self._footer.setObjectName("StickyActionFooter")
        self._footer.setProperty("dirty", "false")
        fl = QHBoxLayout(self._footer)
        fl.setContentsMargins(14, 10, 14, 10)
        fl.setSpacing(10)

        self._dirty_status_lbl = QLabel("当前设置已与设备同步")
        self._dirty_status_lbl.setProperty("role", "muted")
        fl.addWidget(self._dirty_status_lbl, stretch=1)

        self._discard_btn = QPushButton("撤销更改")
        self._discard_btn.setProperty("btnRole", "secondary")
        self._discard_btn.setIconSize(QSize(16, 16))
        self._discard_btn.clicked.connect(self.discard_changes)
        fl.addWidget(self._discard_btn)

        self._save_btn = QPushButton("保存并应用")
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.setIconSize(QSize(16, 16))
        self._save_btn.clicked.connect(self.save_changes)
        fl.addWidget(self._save_btn)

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

    def update_config(self, config: AppConfig) -> None:
        old_theme = self._config.theme
        self._config = config
        self._refresh_action_icons()
        if self._device is not None:
            self._update_header(self._device)
            if old_theme != config.theme and not self._loading:
                self._render_params()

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
        self._footer.hide()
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
        self._header_card.show()
        self._footer.show()
        is_dark = self._config.theme != "light"
        pal = get_palette(self._config.theme)

        self._gauge.set_theme(is_dark)
        self._gauge.set_state(dev.battery_percent, dev.status, animate=animate_gauge)

        display_name = self._config.custom_names.get(dev.device_id, dev.name)
        self._name_lbl.setText(display_name)
        cat_icon = {
            DeviceCategory.MOUSE: "mouse",
            DeviceCategory.HEADSET: "headset",
            DeviceCategory.KEYBOARD: "keyboard",
        }.get(dev.category, "all_devices")
        self._art_lbl.setPixmap(render_ui_pixmap(cat_icon, 20, pal["accent"]))
        self._brand_ico_lbl.setPixmap(get_brand_logo_pixmap(dev.brand, size=24))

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
            meta_parts.append(f"电池电压：{dev.voltage_mv} mV")
        if dev.bt_address:
            meta_parts.append(f"MAC：{dev.bt_address}")
        self._meta_lbl.setText("  ·  ".join(meta_parts))

        has_bat = dev.battery_percent is not None
        self._pin_btn.setVisible(has_bat)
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
        self._footer.show()
        dirty_cnt = len(self.dirty_changes())
        is_dirty = dirty_cnt > 0

        if self._footer.property("dirty") != ("true" if is_dirty else "false"):
            self._footer.setProperty("dirty", "true" if is_dirty else "false")
            self._footer.style().unpolish(self._footer)
            self._footer.style().polish(self._footer)

        if self._loading:
            self._dirty_status_lbl.setText("正在读取参数...")
            self._discard_btn.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._save_btn.setText("保存并应用")
        elif self._saving:
            self._dirty_status_lbl.setText("正在写入硬件与系统设置...")
            self._discard_btn.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._save_btn.setText("正在保存...")
        elif is_dirty:
            self._dirty_status_lbl.setText(f"有 {dirty_cnt} 项未保存更改（点击保存生效）")
            self._discard_btn.setEnabled(True)
            self._save_btn.setEnabled(True)
            self._save_btn.setText("保存并应用")
        else:
            self._dirty_status_lbl.setText("当前设置已与设备同步")
            self._discard_btn.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._save_btn.setText("保存并应用")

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

            slider = NoWheelSlider(Qt.Orientation.Horizontal)
            steps_min = int(param.min_val) // step
            steps_max = int(param.max_val) // step
            slider.setRange(steps_min, steps_max)

            chip_buttons: list[tuple[QPushButton, Any]] = []

            def _refresh_preset_chips(cur_val: Any) -> None:
                for b, pv in chip_buttons:
                    active = int(pv) == int(cur_val)
                    if b.property("activePreset") != ("true" if active else "false"):
                        b.setProperty("activePreset", "true" if active else "false")
                        b.style().unpolish(b)
                        b.style().polish(b)

            def _apply_slider_ui(val: Any) -> None:
                v_int = int(val)
                slider.blockSignals(True)
                slider.setValue(max(steps_min, min(steps_max, round(v_int / step))))
                slider.blockSignals(False)
                val_lbl.setText(f"{v_int}{param.unit}")
                _refresh_preset_chips(v_int)

            def _on_slider_changed(sv: int) -> None:
                actual = sv * step
                val_lbl.setText(f"{actual}{param.unit}")
                _refresh_preset_chips(actual)
                self._set_draft_value(param.key, actual)

            slider.valueChanged.connect(_on_slider_changed)
            vl.addWidget(slider)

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
