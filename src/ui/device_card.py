"""Interactive peripheral card with in-place diff updates, vector icons, and zero-flicker progress bar."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, QTimer, pyqtSignal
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

from src.models import BatteryStatus, ConnectionType, DeviceInfo
from src.ui.brand_assets import (
    get_brand_accent,
    get_brand_logo_pixmap,
    get_device_visual_pixmap,
)
from src.ui.icons import battery_color, connection_color, render_ui_icon, render_ui_pixmap
from src.ui.theme import get_palette
from src.ui.widgets_animated import AnimatedProgressBar


class DeviceCard(QFrame):
    """Selectable card representing a mouse, headset, or keyboard with in-place updates."""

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
        self._art_cache_key: Optional[tuple] = None

        self.setObjectName("DeviceCard")
        self.setProperty("selected", "true" if is_selected else "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        self._build_ui()
        self.update_device(
            device,
            display_name=display_name,
            custom_icon_path=custom_icon_path,
            is_pinned=is_pinned,
            is_selected=is_selected,
            theme=theme,
            initial=True,
        )

        if animate_entrance:
            self._play_entrance(entrance_delay_ms)

    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._stripe = QFrame()
        self._stripe.setFixedWidth(4)
        outer.addWidget(self._stripe)

        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(12, 11, 13, 11)
        root.setSpacing(7)

        top_row = QHBoxLayout()
        top_row.setSpacing(11)

        self._art_box = QLabel()
        self._art_box.setObjectName("DeviceArtBox")
        self._art_box.setFixedSize(50, 50)
        self._art_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top_row.addWidget(self._art_box)

        info_col = QVBoxLayout()
        info_col.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setSpacing(6)

        self._name_lbl = QLabel("")
        self._name_lbl.setStyleSheet("font-size: 13.5px; font-weight: 700;")
        title_row.addWidget(self._name_lbl)

        self._brand_ico = QLabel()
        self._brand_ico.setFixedSize(16, 16)
        title_row.addWidget(self._brand_ico)

        self._brand_lbl = QLabel("")
        self._brand_lbl.setProperty("badge", "brand")
        title_row.addWidget(self._brand_lbl)
        title_row.addStretch()
        info_col.addLayout(title_row)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)

        self._conn_badge = QLabel("")
        meta_row.addWidget(self._conn_badge)

        self._cat_badge = QLabel("")
        self._cat_badge.setProperty("badge", "category")
        meta_row.addWidget(self._cat_badge)

        self._proto_lbl = QLabel("")
        self._proto_lbl.setProperty("role", "muted")
        meta_row.addWidget(self._proto_lbl)
        meta_row.addStretch()
        info_col.addLayout(meta_row)

        top_row.addLayout(info_col, stretch=1)

        right_col = QVBoxLayout()
        right_col.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        right_col.setSpacing(3)

        val_row = QHBoxLayout()
        val_row.setSpacing(5)
        val_row.setAlignment(Qt.AlignmentFlag.AlignRight)

        self._pct_lbl = QLabel("")
        val_row.addWidget(self._pct_lbl)

        self._pin_btn = QPushButton("")
        self._pin_btn.setObjectName("PinButton")
        self._pin_btn.setCheckable(True)
        self._pin_btn.setFixedSize(28, 26)
        self._pin_btn.setIconSize(QSize(13, 13))
        self._pin_btn.setToolTip("置顶显示到系统托盘图标")
        self._pin_btn.clicked.connect(
            lambda checked: self.pin_toggled.emit(self.device.device_id, checked)
        )
        val_row.addWidget(self._pin_btn)

        right_col.addLayout(val_row)

        status_row = QHBoxLayout()
        status_row.setSpacing(4)
        status_row.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._status_ico = QLabel()
        self._status_ico.setFixedSize(12, 12)
        self._status_lbl = QLabel("")
        self._status_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        status_row.addWidget(self._status_ico)
        status_row.addWidget(self._status_lbl)
        right_col.addLayout(status_row)

        top_row.addLayout(right_col)
        root.addLayout(top_row)

        self._bar = AnimatedProgressBar(height=5)
        root.addWidget(self._bar)

        outer.addWidget(content, stretch=1)

    def update_device(
        self,
        device: DeviceInfo,
        *,
        display_name: str,
        custom_icon_path: str = "",
        is_pinned: bool = False,
        is_selected: bool = False,
        theme: str = "dark",
        initial: bool = False,
    ) -> None:
        """Update all card fields in place without recreating child widgets or resetting bars."""
        self.device = device
        self.display_name = display_name
        self.custom_icon_path = custom_icon_path
        self.is_pinned = is_pinned
        self.theme = theme

        is_dark = theme != "light"
        pal = get_palette(theme)
        accent = battery_color(device.battery_percent, device.status)
        brand_accent = get_brand_accent(device.brand)
        conn_col = connection_color(device.connection)

        self._stripe.setStyleSheet(
            f"background-color: {brand_accent.name()}; border-top-left-radius: 14px; border-bottom-left-radius: 14px;"
        )

        art_key = (device.brand, device.category.value, custom_icon_path, is_dark)
        if self._art_cache_key != art_key:
            self._art_cache_key = art_key
            self._art_box.setPixmap(
                get_device_visual_pixmap(
                    device, size=44, custom_icon_path=custom_icon_path, is_dark=is_dark
                )
            )
            self._brand_ico.setPixmap(get_brand_logo_pixmap(device.brand, size=16))

        self._name_lbl.setText(display_name)
        self._brand_lbl.setText(device.brand)

        self._conn_badge.setText(device.connection.label)
        self._conn_badge.setStyleSheet(
            f"background-color: {conn_col.name()}; color: #FFFFFF; "
            "border-radius: 6px; padding: 1px 7px; font-size: 10.5px; font-weight: 600;"
        )
        self._cat_badge.setText(device.category.label)
        self._proto_lbl.setText(device.protocol or "")
        self._proto_lbl.setVisible(bool(device.protocol))

        if device.battery_percent is not None:
            self._pct_lbl.setText(f"{device.battery_percent}%")
            self._pct_lbl.setStyleSheet(
                f"font-size: 19px; font-weight: 800; color: {accent.name()};"
            )
            self._pin_btn.setVisible(True)
            self._pin_btn.blockSignals(True)
            self._pin_btn.setChecked(is_pinned)
            pin_col = pal["accent"] if is_pinned else pal["text_muted"]
            self._pin_btn.setIcon(
                render_ui_icon("pin_filled" if is_pinned else "pin", size=13, color=pin_col)
            )
            self._pin_btn.blockSignals(False)
            self._bar.setVisible(True)
            self._bar.set_theme(is_dark)
            self._bar.set_state(device.battery_percent, device.status, animate=not initial)
        else:
            self._pct_lbl.setText("有线")
            self._pct_lbl.setStyleSheet(
                f"font-size: 15px; font-weight: 700; color: {accent.name()};"
            )
            self._pin_btn.setVisible(False)
            self._bar.setVisible(False)

        if device.status == BatteryStatus.CHARGING:
            self._status_ico.setPixmap(render_ui_pixmap("bolt", size=12, color=accent))
            self._status_ico.setVisible(True)
        elif device.status == BatteryStatus.SLEEPING:
            self._status_ico.setPixmap(render_ui_pixmap("sleep", size=12, color=accent))
            self._status_ico.setVisible(True)
        elif device.status == BatteryStatus.WIRED_POWER:
            self._status_ico.setPixmap(render_ui_pixmap("wired", size=12, color=accent))
            self._status_ico.setVisible(True)
        else:
            self._status_ico.setVisible(False)

        self._status_lbl.setText(device.status.label)
        self._status_lbl.setStyleSheet(
            f"font-size: 10.5px; color: {accent.name()}; font-weight: 600;"
        )

        self.set_selected_state(is_selected)

    def _play_entrance(self, delay_ms: int) -> None:
        eff = QGraphicsOpacityEffect(self)
        eff.setOpacity(0.0)
        self.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(240)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda: self.setGraphicsEffect(None))
        if delay_ms > 0:
            QTimer.singleShot(delay_ms, anim.start)
        else:
            anim.start()

    def set_selected_state(self, is_selected: bool) -> None:
        if self.is_selected == is_selected and self.property("selected") == ("true" if is_selected else "false"):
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
        pal = get_palette(self.theme)
        ic_col = pal["text_secondary"]

        menu = QMenu(self)

        tune_act = QAction(render_ui_icon("settings", 14, ic_col), "打开参数控制面板", menu)
        tune_act.triggered.connect(lambda: self.selected.emit(self.device.device_id))
        menu.addAction(tune_act)

        if self.device.battery_percent is not None:
            pin_act = QAction(
                render_ui_icon("pin_filled" if self.is_pinned else "pin", 14, ic_col),
                "取消托盘置顶" if self.is_pinned else "置顶显示到托盘图标",
                menu,
            )
            pin_act.triggered.connect(
                lambda: self.pin_toggled.emit(self.device.device_id, not self.is_pinned)
            )
            menu.addAction(pin_act)

        menu.addSeparator()

        icon_act = QAction(render_ui_icon("image", 14, ic_col), "更换自定义图标图片...", menu)
        icon_act.triggered.connect(lambda: self.change_icon_requested.emit(self.device.device_id))
        menu.addAction(icon_act)

        if self.custom_icon_path:
            reset_ico_act = QAction(render_ui_icon("undo", 14, ic_col), "恢复默认品牌图标", menu)
            reset_ico_act.triggered.connect(
                lambda: self.reset_icon_requested.emit(self.device.device_id)
            )
            menu.addAction(reset_ico_act)

        rename_act = QAction(render_ui_icon("rename", 14, ic_col), "重命名设备别名", menu)
        rename_act.triggered.connect(
            lambda: self.rename_requested.emit(self.device.device_id, self.display_name)
        )
        menu.addAction(rename_act)

        if self.display_name != self.device.name:
            reset_act = QAction(render_ui_icon("undo", 14, ic_col), "恢复默认名称", menu)
            reset_act.triggered.connect(
                lambda: self.reset_name_requested.emit(self.device.device_id)
            )
            menu.addAction(reset_act)

        menu.exec(self.mapToGlobal(pos))
