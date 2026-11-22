"""Right-hand interactive device detail & parameter control panel."""

from __future__ import annotations

from collections import defaultdict
from typing import Optional

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.config import AppConfig
from src.controls.models import DeviceParam, ParamType
from src.models import DeviceInfo
from src.ui.brand_assets import get_brand_logo_pixmap, get_device_visual_pixmap
from src.ui.icons import connection_color
from src.ui.widgets_animated import AnimatedToggleSwitch, CircularBatteryGauge


class DeviceControlPanel(QWidget):
    """Displays selected device gauge, brand artwork, and live interactive controls."""

    param_apply_requested = pyqtSignal(object, str, object)  # (DeviceInfo, key, value)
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
        self._loading = False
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

        self._gauge = CircularBatteryGauge(size=98, stroke_width=8.0)
        hl.addWidget(self._gauge)

        info_col = QVBoxLayout()
        info_col.setSpacing(5)

        top_name_row = QHBoxLayout()
        top_name_row.setSpacing(8)
        self._art_lbl = QLabel()
        self._art_lbl.setFixedSize(28, 28)
        top_name_row.addWidget(self._art_lbl)

        self._name_lbl = QLabel("请选择左侧外设")
        self._name_lbl.setStyleSheet("font-size: 16px; font-weight: 700;")
        top_name_row.addWidget(self._name_lbl, stretch=1)

        self._brand_ico_lbl = QLabel()
        self._brand_ico_lbl.setFixedSize(22, 22)
        top_name_row.addWidget(self._brand_ico_lbl)
        info_col.addLayout(top_name_row)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(6)
        self._brand_badge = QLabel("-")
        self._conn_badge = QLabel("-")
        self._proto_badge = QLabel("")
        self._proto_badge.setStyleSheet("color: #94A3B8; font-size: 11px;")
        badge_row.addWidget(self._brand_badge)
        badge_row.addWidget(self._conn_badge)
        badge_row.addWidget(self._proto_badge)
        badge_row.addStretch()
        info_col.addLayout(badge_row)

        self._meta_lbl = QLabel("")
        self._meta_lbl.setStyleSheet("color: #94A3B8; font-size: 11px;")
        info_col.addWidget(self._meta_lbl)

        action_row = QHBoxLayout()
        action_row.setSpacing(6)
        self._reload_btn = QPushButton("读取参数")
        self._reload_btn.clicked.connect(self._on_reload_clicked)
        self._rename_btn = QPushButton("重命名")
        self._rename_btn.clicked.connect(self._on_rename_clicked)
        self._icon_btn = QPushButton("更换图标")
        self._icon_btn.clicked.connect(self._on_change_icon_clicked)
        self._pin_btn = QPushButton("📌 置顶托盘")
        self._pin_btn.setObjectName("PinButton")
        self._pin_btn.setCheckable(True)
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

        self._set_empty_state()

    def update_config(self, config: AppConfig) -> None:
        self._config = config
        if self._device is not None:
            self._update_header(self._device)

    def set_device(self, device: Optional[DeviceInfo], force_reload: bool = False) -> None:
        if device is None:
            self._device = None
            self._set_empty_state()
            return

        changed_id = self._device is None or self._device.device_id != device.device_id
        self._device = device
        self._update_header(device)

        if changed_id or force_reload:
            self._loading = True
            self._render_loading_state()
            self.reload_params_requested.emit(device)

    def set_params(self, device_id: str, params: list[DeviceParam]) -> None:
        if self._device is None or self._device.device_id != device_id:
            return
        self._loading = False
        self._params = list(params)
        self._render_params()
        self._fade_in_body()

    def _set_empty_state(self) -> None:
        self._header_card.hide()
        self._clear_body()
        card = QFrame()
        card.setObjectName("EmptyCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(24, 48, 24, 48)
        t1 = QLabel("设备详情与参数控制")
        t1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t1.setStyleSheet("font-size: 15px; font-weight: 700;")
        t2 = QLabel("在左侧点击任意鼠标、耳机或键盘卡片，\n即可查看高清品牌详情并实时调节 DPI、回报率、EQ 音效、音量及系统手感参数。")
        t2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t2.setWordWrap(True)
        t2.setStyleSheet("color: #94A3B8; font-size: 12px;")
        cl.addWidget(t1)
        cl.addWidget(t2)
        self._body_layout.addWidget(card)
        self._body_layout.addStretch()

    def _update_header(self, dev: DeviceInfo) -> None:
        self._header_card.show()
        is_dark = self._config.theme != "light"
        self._gauge.set_theme(is_dark)
        self._gauge.set_state(dev.battery_percent, dev.status)

        display_name = self._config.custom_names.get(dev.device_id, dev.name)
        custom_ico = self._config.custom_icons.get(dev.device_id, "")
        self._name_lbl.setText(display_name)
        self._art_lbl.setPixmap(
            get_device_visual_pixmap(dev, size=28, custom_icon_path=custom_ico, is_dark=is_dark)
        )
        self._brand_ico_lbl.setPixmap(get_brand_logo_pixmap(dev.brand, size=22))

        brand_bg = "#0F172A" if is_dark else "#E2E8F0"
        brand_fg = "#E2E8F0" if is_dark else "#1E293B"
        self._brand_badge.setText(dev.brand)
        self._brand_badge.setStyleSheet(
            f"background-color: {brand_bg}; color: {brand_fg}; border-radius: 5px; padding: 2px 8px; font-size: 11px; font-weight: 600;"
        )

        ccol = connection_color(dev.connection)
        self._conn_badge.setText(dev.connection.label)
        self._conn_badge.setStyleSheet(
            f"background-color: {ccol.name()}; color: #FFFFFF; border-radius: 5px; padding: 2px 8px; font-size: 11px; font-weight: 600;"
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
        self._pin_btn.setText("📌 已置顶" if is_pinned else "📌 置顶托盘")
        self._pin_btn.blockSignals(False)

    def _clear_body(self) -> None:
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
        lbl.setStyleSheet("color: #94A3B8; font-size: 12.5px;")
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
            sl.setSpacing(12)

            hdr = QLabel(section_title)
            hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #38BDF8;")
            sl.addWidget(hdr)

            for param in items:
                sl.addWidget(self._build_param_widget(param))

            self._body_layout.addWidget(sec)

        # Always render personalization & monitoring alert section
        self._body_layout.addWidget(self._build_personalization_section(self._device))
        self._body_layout.addStretch()

    def _build_param_widget(self, param: DeviceParam) -> QWidget:
        wrap = QWidget()
        vl = QVBoxLayout(wrap)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(6)

        if param.param_type == ParamType.SLIDER:
            top = QHBoxLayout()
            lbl = QLabel(param.label)
            lbl.setStyleSheet("font-size: 12.5px; font-weight: 600;")
            val_lbl = QLabel(f"{param.value}{param.unit}")
            val_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #38BDF8;")
            top.addWidget(lbl)
            top.addStretch()
            top.addWidget(val_lbl)
            vl.addLayout(top)

            slider = QSlider(Qt.Orientation.Horizontal)
            steps_min = param.min_val // max(1, param.step)
            steps_max = param.max_val // max(1, param.step)
            cur_step = int(param.value) // max(1, param.step)
            slider.setRange(steps_min, steps_max)
            slider.setValue(max(steps_min, min(steps_max, cur_step)))
            slider.valueChanged.connect(
                lambda sv, st=param.step, u=param.unit, target_lbl=val_lbl: target_lbl.setText(
                    f"{sv * st}{u}"
                )
            )
            slider.sliderReleased.connect(
                lambda sl=slider, p=param: self._emit_apply(p.key, sl.value() * max(1, p.step))
            )
            vl.addWidget(slider)

            if param.presets:
                prow = QHBoxLayout()
                prow.setSpacing(6)
                for text, pval in param.presets:
                    btn = QPushButton(text)
                    btn.setProperty("presetChip", True)
                    btn.clicked.connect(
                        lambda _chk, sl=slider, p=param, pv=pval, lbl_w=val_lbl: (
                            sl.setValue(int(pv) // max(1, p.step)),
                            lbl_w.setText(f"{pv}{p.unit}"),
                            self._emit_apply(p.key, pv),
                        )
                    )
                    prow.addWidget(btn)
                prow.addStretch()
                vl.addLayout(prow)

        elif param.param_type == ParamType.CHOICE:
            lbl = QLabel(param.label)
            lbl.setStyleSheet("font-size: 12.5px; font-weight: 600;")
            vl.addWidget(lbl)

            brow = QHBoxLayout()
            brow.setSpacing(6)
            buttons: list[QPushButton] = []
            for text, cval in param.choices:
                btn = QPushButton(text)
                btn.setProperty("segmented", True)
                btn.setCheckable(True)
                btn.setChecked(cval == param.value)
                buttons.append(btn)
                brow.addWidget(btn)

            def _on_choice_click(clicked_btn: QPushButton, p_key: str, chosen_val) -> None:
                for b in buttons:
                    b.setChecked(b is clicked_btn)
                self._emit_apply(p_key, chosen_val)

            for btn, (_, cval) in zip(buttons, param.choices):
                btn.clicked.connect(
                    lambda _chk, b=btn, k=param.key, v=cval: _on_choice_click(b, k, v)
                )
            brow.addStretch()
            vl.addLayout(brow)

        elif param.param_type == ParamType.TOGGLE:
            row = QHBoxLayout()
            lbl = QLabel(param.label)
            lbl.setStyleSheet("font-size: 12.5px; font-weight: 600;")
            sw = AnimatedToggleSwitch()
            sw.setCheckedNoAnim(bool(param.value))
            sw.toggled.connect(lambda chk, k=param.key: self._emit_apply(k, chk))
            row.addWidget(lbl)
            row.addStretch()
            row.addWidget(sw)
            vl.addLayout(row)

        if param.hint:
            hint_lbl = QLabel(param.hint)
            hint_lbl.setStyleSheet("color: #64748B; font-size: 11px;")
            hint_lbl.setWordWrap(True)
            vl.addWidget(hint_lbl)

        return wrap

    def _build_personalization_section(self, dev: DeviceInfo) -> QFrame:
        sec = QFrame()
        sec.setObjectName("ControlSection")
        sl = QVBoxLayout(sec)
        sl.setContentsMargins(16, 13, 16, 14)
        sl.setSpacing(10)

        hdr = QLabel("监控与个性化")
        hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #38BDF8;")
        sl.addWidget(hdr)

        if dev.battery_percent is not None:
            trow = QHBoxLayout()
            tlbl = QLabel("单设备低电量提醒阈值：")
            tlbl.setStyleSheet("font-size: 12.5px; font-weight: 600;")
            spin = QSpinBox()
            spin.setRange(0, 50)
            spin.setSpecialValueText(f"跟随全局 ({self._config.low_battery_threshold}%)")
            spin.setSuffix(" %")
            spin.setValue(int(self._config.device_low_thresholds.get(dev.device_id, 0)))
            apply_t = QPushButton("应用阈值")
            apply_t.clicked.connect(
                lambda: self.device_threshold_changed.emit(dev.device_id, int(spin.value()))
            )
            trow.addWidget(tlbl)
            trow.addWidget(spin)
            trow.addWidget(apply_t)
            trow.addStretch()
            sl.addLayout(trow)

        icon_row = QHBoxLayout()
        icon_lbl = QLabel("设备展示图标：")
        icon_lbl.setStyleSheet("font-size: 12.5px; font-weight: 600;")
        pick_btn = QPushButton("选择本地图片...")
        pick_btn.clicked.connect(lambda: self.change_icon_requested.emit(dev.device_id))
        icon_row.addWidget(icon_lbl)
        icon_row.addWidget(pick_btn)
        if dev.device_id in self._config.custom_icons:
            rst_btn = QPushButton("恢复默认")
            rst_btn.clicked.connect(lambda: self.reset_icon_requested.emit(dev.device_id))
            icon_row.addWidget(rst_btn)
        icon_row.addStretch()
        sl.addLayout(icon_row)

        return sec

    def _emit_apply(self, key: str, value) -> None:
        if self._device is not None:
            self.param_apply_requested.emit(self._device, key, value)

    def _on_reload_clicked(self) -> None:
        if self._device is not None:
            self._render_loading_state()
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
        anim.setDuration(220)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda: self._body.setGraphicsEffect(None))
        anim.start()
