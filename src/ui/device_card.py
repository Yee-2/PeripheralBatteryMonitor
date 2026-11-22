"""Interactive peripheral card with brand PNG logo, product artwork, animated progress bar, and selection."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QMouseEvent
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.models import BatteryStatus, DeviceInfo
from src.ui.brand_assets import (
    get_brand_accent,
    get_brand_logo_pixmap,
    get_device_visual_pixmap,
)
from src.ui.icons import battery_color, connection_color
from src.ui.widgets_animated import AnimatedProgressBar


class DeviceCard(QFrame):
    """Selectable card representing a mouse, headset, or keyboard."""

    selected = pyqtSignal(str)
    pin_toggled = pyqtSignal(str, bool)
    rename_requested = pyqtSignal(str, str)
    reset_name_requested = pyqtSignal(str)
    change_icon_requested = pyqtSignal(str)
    reset_icon_requested = pyqtSignal(str)

    def __init__(
        self,
        device: DeviceInfo,
        *,
        display_name: str,
        custom_icon_path: str = "",
        is_pinned: bool = False,
        is_selected: bool = False,
        theme: str = "dark",
        animate_entrance: bool = False,
        entrance_delay_ms: int = 0,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.device = device
        self.display_name = display_name
        self.custom_icon_path = custom_icon_path
        self.is_pinned = is_pinned
        self.is_selected = is_selected
        self.theme = theme

        self.setObjectName("DeviceCard")
        self.setProperty("selected", "true" if is_selected else "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self._build_ui()

        if animate_entrance:
            self._play_entrance(entrance_delay_ms)

    def _build_ui(self) -> None:
        dev = self.device
        accent = battery_color(dev.battery_percent, dev.status)
        brand_accent = get_brand_accent(dev.brand)
        conn_col = connection_color(dev.connection)
        is_dark = self.theme != "light"

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Left brand accent stripe
        stripe = QFrame()
        stripe.setFixedWidth(4)
        stripe.setStyleSheet(
            f"background-color: {brand_accent.name()}; border-top-left-radius: 14px; border-bottom-left-radius: 14px;"
        )
        outer.addWidget(stripe)

        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(12, 11, 13, 11)
        root.setSpacing(7)

        top_row = QHBoxLayout()
        top_row.setSpacing(11)

        # Product illustration + brand corner badge
        art_box = QLabel()
        art_box.setFixedSize(50, 50)
        art_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        art_bg = "rgba(11, 17, 32, 0.85)" if is_dark else "#F1F5F9"
        art_box.setStyleSheet(
            f"background-color: {art_bg}; border: 1px solid rgba(148, 163, 184, 0.25); border-radius: 12px;"
        )
        art_box.setPixmap(
            get_device_visual_pixmap(
                dev, size=44, custom_icon_path=self.custom_icon_path, is_dark=is_dark
            )
        )
        top_row.addWidget(art_box)

        # Middle info column
        info_col = QVBoxLayout()
        info_col.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setSpacing(6)

        name_lbl = QLabel(self.display_name)
        name_lbl.setStyleSheet("font-size: 13.5px; font-weight: 700;")
        title_row.addWidget(name_lbl)

        # Small crisp brand icon next to brand tag
        brand_ico = QLabel()
        brand_ico.setFixedSize(16, 16)
        brand_ico.setPixmap(get_brand_logo_pixmap(dev.brand, size=16))
        title_row.addWidget(brand_ico)

        brand_lbl = QLabel(dev.brand)
        brand_bg = "#0F172A" if is_dark else "#E2E8F0"
        brand_fg = "#CBD5E1" if is_dark else "#334155"
        brand_lbl.setStyleSheet(
            f"background-color: {brand_bg}; color: {brand_fg}; "
            "border-radius: 5px; padding: 1px 6px; font-size: 10.5px; font-weight: 600;"
        )
        title_row.addWidget(brand_lbl)
        title_row.addStretch()
        info_col.addLayout(title_row)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)

        conn_badge = QLabel(dev.connection.label)
        conn_badge.setStyleSheet(
            f"background-color: {conn_col.name()}; color: #FFFFFF; "
            "border-radius: 5px; padding: 1px 7px; font-size: 10.5px; font-weight: 600;"
        )
        meta_row.addWidget(conn_badge)

        cat_badge = QLabel(dev.category.label)
        cat_bg = "#243247" if is_dark else "#E2E8F0"
        cat_fg = "#94A3B8" if is_dark else "#475569"
        cat_badge.setStyleSheet(
            f"background-color: {cat_bg}; color: {cat_fg}; "
            "border-radius: 5px; padding: 1px 6px; font-size: 10.5px;"
        )
        meta_row.addWidget(cat_badge)

        if dev.protocol:
            proto_lbl = QLabel(dev.protocol)
            proto_lbl.setStyleSheet("color: #94A3B8; font-size: 10.5px;")
            meta_row.addWidget(proto_lbl)
        meta_row.addStretch()
        info_col.addLayout(meta_row)

        top_row.addLayout(info_col, stretch=1)

        # Right battery readout & pin control
        right_col = QVBoxLayout()
        right_col.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        right_col.setSpacing(3)

        val_row = QHBoxLayout()
        val_row.setSpacing(5)
        val_row.setAlignment(Qt.AlignmentFlag.AlignRight)

        if dev.battery_percent is not None:
            pct_lbl = QLabel(f"{dev.battery_percent}%")
            pct_lbl.setStyleSheet(f"font-size: 19px; font-weight: 800; color: {accent.name()};")
            val_row.addWidget(pct_lbl)

            pin_btn = QPushButton("📌")
            pin_btn.setObjectName("PinButton")
            pin_btn.setCheckable(True)
            pin_btn.setChecked(self.is_pinned)
            pin_btn.setFixedWidth(28)
            pin_btn.setToolTip("置顶显示到系统托盘图标")
            pin_btn.clicked.connect(lambda checked: self.pin_toggled.emit(dev.device_id, checked))
            val_row.addWidget(pin_btn)
        else:
            wired_lbl = QLabel("有线")
            wired_lbl.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {accent.name()};")
            val_row.addWidget(wired_lbl)

        right_col.addLayout(val_row)

        status_text = dev.status.label
        if dev.status == BatteryStatus.CHARGING:
            status_text = "充电中 ⚡"
        elif dev.status == BatteryStatus.SLEEPING:
            status_text = "休眠中"
        status_lbl = QLabel(status_text)
        status_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        status_lbl.setStyleSheet(f"font-size: 10.5px; color: {accent.name()}; font-weight: 600;")
        right_col.addWidget(status_lbl)

        top_row.addLayout(right_col)
        root.addLayout(top_row)

        if dev.battery_percent is not None:
            bar = AnimatedProgressBar(height=5)
            bar.set_theme(is_dark)
            bar.set_state(dev.battery_percent, dev.status)
            root.addWidget(bar)

        outer.addWidget(content, stretch=1)

    def _play_entrance(self, delay_ms: int) -> None:
        eff = QGraphicsOpacityEffect(self)
        eff.setOpacity(0.0)
        self.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(260)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda: self.setGraphicsEffect(None))
        if delay_ms > 0:
            from PyQt6.QtCore import QTimer

            QTimer.singleShot(delay_ms, anim.start)
        else:
            anim.start()

    def set_selected_state(self, is_selected: bool) -> None:
        if self.is_selected == is_selected:
            return
        self.is_selected = is_selected
        self.setProperty("selected", "true" if is_selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.selected.emit(self.device.device_id)
        super().mousePressEvent(event)

    def _show_context_menu(self, pos) -> None:
        self.selected.emit(self.device.device_id)
        menu = QMenu(self)

        tune_act = QAction("打开参数控制面板", menu)
        tune_act.triggered.connect(lambda: self.selected.emit(self.device.device_id))
        menu.addAction(tune_act)

        if self.device.battery_percent is not None:
            pin_act = QAction(
                "取消托盘置顶" if self.is_pinned else "置顶显示到托盘图标", menu
            )
            pin_act.triggered.connect(
                lambda: self.pin_toggled.emit(self.device.device_id, not self.is_pinned)
            )
            menu.addAction(pin_act)

        menu.addSeparator()

        icon_act = QAction("更换自定义图标图片...", menu)
        icon_act.triggered.connect(lambda: self.change_icon_requested.emit(self.device.device_id))
        menu.addAction(icon_act)

        if self.custom_icon_path:
            reset_ico_act = QAction("恢复默认品牌图标", menu)
            reset_ico_act.triggered.connect(
                lambda: self.reset_icon_requested.emit(self.device.device_id)
            )
            menu.addAction(reset_ico_act)

        rename_act = QAction("重命名设备别名", menu)
        rename_act.triggered.connect(
            lambda: self.rename_requested.emit(self.device.device_id, self.display_name)
        )
        menu.addAction(rename_act)

        if self.display_name != self.device.name:
            reset_act = QAction("恢复默认名称", menu)
            reset_act.triggered.connect(
                lambda: self.reset_name_requested.emit(self.device.device_id)
            )
            menu.addAction(reset_act)

        menu.exec(self.mapToGlobal(pos))
