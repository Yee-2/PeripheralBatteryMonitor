"""Interactive peripheral card with custom QPainter rounded border, embedded brand pill stripe, and zero-flicker updates."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QBrush, QColor, QLinearGradient, QMouseEvent, QPainter, QPaintEvent, QPen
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

from src.core.status import describe_device_battery
from src.models import BatteryStatus, DeviceInfo
from src.ui.brand_assets import (
    get_brand_accent,
    get_brand_logo_pixmap,
    get_device_visual_pixmap,
)
from src.ui.icons import battery_color, connection_color, render_ui_icon, render_ui_pixmap
from src.ui.theme import get_palette
from src.ui.widgets_animated import AnimatedProgressBar


class DeviceCard(QFrame):
    """Selectable card representing a mouse, headset, or keyboard with custom rounded border painting."""

    selected = pyqtSignal(str)
    pin_toggled = pyqtSignal(str, bool)
    favorite_toggled = pyqtSignal(str, bool)
    hide_requested = pyqtSignal(str)
    move_requested = pyqtSignal(str, int)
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
        is_favorite: bool = False,
        is_selected: bool = False,
        low_threshold: int = 20,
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
        self.is_favorite = is_favorite
        self.is_selected = is_selected
        self.low_threshold = low_threshold
        self.theme = theme
        self._hovered = False
        self._art_cache_key: Optional[tuple] = None
        self._last_render_sig: Optional[tuple] = None

        self.setObjectName("DeviceCardPaint")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        self._build_ui()
        self.update_device(
            device,
            display_name=display_name,
            custom_icon_path=custom_icon_path,
            is_pinned=is_pinned,
            is_favorite=is_favorite,
            is_selected=is_selected,
            low_threshold=low_threshold,
            theme=theme,
            initial=True,
        )

        if animate_entrance:
            self._play_entrance(entrance_delay_ms)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 12, 14, 12)
        root.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        self._art_box = QLabel()
        self._art_box.setObjectName("DeviceArtBox")
        self._art_box.setFixedSize(50, 50)
        self._art_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top_row.addWidget(self._art_box)

        info_col = QVBoxLayout()
        info_col.setSpacing(5)

        title_row = QHBoxLayout()
        title_row.setSpacing(6)

        self._name_lbl = QLabel("")
        self._name_lbl.setStyleSheet("font-size: 13.5px; font-weight: 700;")
        title_row.addWidget(self._name_lbl)

        self._fav_ico = QLabel()
        self._fav_ico.setFixedSize(13, 13)
        self._fav_ico.setVisible(False)
        title_row.addWidget(self._fav_ico)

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
        val_row.setSpacing(6)
        val_row.setAlignment(Qt.AlignmentFlag.AlignRight)

        self._pct_lbl = QLabel("")
        val_row.addWidget(self._pct_lbl)

        self._pin_btn = QPushButton("")
        self._pin_btn.setObjectName("PinButton")
        self._pin_btn.setCheckable(True)
        self._pin_btn.setFixedSize(28, 28)
        self._pin_btn.setIconSize(QSize(14, 14))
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

    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        is_dark = self.theme != "light"
        card_rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        radius = 14.0

        if is_dark:
            if self.is_selected:
                bg_grad = QLinearGradient(card_rect.topLeft(), card_rect.bottomLeft())
                bg_grad.setColorAt(0.0, QColor("#1E2E4A"))
                bg_grad.setColorAt(1.0, QColor("#18253C"))
                border_col = QColor("#38BDF8")
                border_w = 1.6
            elif self._hovered:
                bg_grad = QLinearGradient(card_rect.topLeft(), card_rect.bottomLeft())
                bg_grad.setColorAt(0.0, QColor("#1B2840"))
                bg_grad.setColorAt(1.0, QColor("#162033"))
                border_col = QColor("#38BDF8")
                border_w = 1.2
            else:
                bg_grad = QLinearGradient(card_rect.topLeft(), card_rect.bottomLeft())
                bg_grad.setColorAt(0.0, QColor("#172236"))
                bg_grad.setColorAt(1.0, QColor("#141E30"))
                border_col = QColor("#253349")
                border_w = 1.0
        else:
            if self.is_selected:
                bg_grad = QLinearGradient(card_rect.topLeft(), card_rect.bottomLeft())
                bg_grad.setColorAt(0.0, QColor("#F0F9FF"))
                bg_grad.setColorAt(1.0, QColor("#FFFFFF"))
                border_col = QColor("#0284C7")
                border_w = 1.6
            elif self._hovered:
                bg_grad = QLinearGradient(card_rect.topLeft(), card_rect.bottomLeft())
                bg_grad.setColorAt(0.0, QColor("#FAFCFF"))
                bg_grad.setColorAt(1.0, QColor("#F8FAFC"))
                border_col = QColor("#0EA5E9")
                border_w = 1.2
            else:
                bg_grad = QLinearGradient(card_rect.topLeft(), card_rect.bottomLeft())
                bg_grad.setColorAt(0.0, QColor("#FFFFFF"))
                bg_grad.setColorAt(1.0, QColor("#FCFDFE"))
                border_col = QColor("#E2E8F0")
                border_w = 1.0

        p.setBrush(QBrush(bg_grad))
        p.setPen(QPen(border_col, border_w))
        p.drawRoundedRect(card_rect, radius, radius)

        # Embedded rounded brand accent stripe strictly inside the card boundary
        brand_accent = get_brand_accent(self.device.brand)
        stripe_h = max(16.0, card_rect.height() - 24.0)
        stripe_rect = QRectF(card_rect.left() + 6.5, card_rect.top() + 12.0, 3.6, stripe_h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(brand_accent))
        p.drawRoundedRect(stripe_rect, 1.8, 1.8)
        p.end()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def update_device(
        self,
        device: DeviceInfo,
        *,
        display_name: str,
        custom_icon_path: str = "",
        is_pinned: bool = False,
        is_favorite: bool = False,
        is_selected: bool = False,
        low_threshold: int = 20,
        theme: str = "dark",
        initial: bool = False,
    ) -> None:
        """Update all card fields in place without recreating child widgets or resetting bars."""
        render_sig = (
            device.device_id,
            display_name,
            device.brand,
            device.category.value,
            device.connection.value,
            device.protocol,
            device.battery_percent,
            device.status.value,
            device.is_online,
            custom_icon_path,
            is_pinned,
            is_favorite,
            is_selected,
            low_threshold,
            theme,
        )
        if not initial and self._last_render_sig == render_sig:
            self.device = device
            return
        self._last_render_sig = render_sig

        self.device = device
        self.display_name = display_name
        self.custom_icon_path = custom_icon_path
        self.is_pinned = is_pinned
        self.is_favorite = is_favorite
        self.low_threshold = low_threshold
        self.theme = theme

        is_dark = theme != "light"
        pal = get_palette(theme)
        disp = describe_device_battery(device, low_threshold=low_threshold)
        accent = (
            QColor(pal["danger"])
            if disp.is_warning
            else (
                QColor(pal["text_muted"])
                if (disp.is_unknown or disp.is_offline)
                else battery_color(device.battery_percent, device.status)
            )
        )
        conn_col = connection_color(device.connection)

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
        self._fav_ico.setVisible(is_favorite)
        if is_favorite:
            self._fav_ico.setPixmap(render_ui_pixmap("star_filled", size=13, color="#F59E0B"))
        self._brand_lbl.setText(device.brand)

        # Tinted translucent connection pill badge
        pill_bg = QColor(conn_col.red(), conn_col.green(), conn_col.blue(), 34 if is_dark else 26)
        pill_bd = QColor(conn_col.red(), conn_col.green(), conn_col.blue(), 110 if is_dark else 90)
        pill_fg = conn_col.lighter(135).name() if is_dark else conn_col.darker(115).name()
        self._conn_badge.setText(device.connection.label)
        self._conn_badge.setStyleSheet(
            f"background-color: rgba({pill_bg.red()}, {pill_bg.green()}, {pill_bg.blue()}, {pill_bg.alpha()}); "
            f"color: {pill_fg}; "
            f"border: 1px solid rgba({pill_bd.red()}, {pill_bd.green()}, {pill_bd.blue()}, {pill_bd.alpha()}); "
            "border-radius: 6px; padding: 1px 7px; font-size: 10.5px; font-weight: 600;"
        )
        self._cat_badge.setText(device.category.label)
        self._proto_lbl.setText(device.protocol or "")
        self._proto_lbl.setVisible(bool(device.protocol))

        if disp.show_bar and device.battery_percent is not None:
            self._pct_lbl.setText(disp.primary_text)
            self._pct_lbl.setStyleSheet(
                f"font-size: 19px; font-weight: 800; color: {accent.name()};"
            )
            self._pin_btn.setVisible(disp.show_pin)
            self._pin_btn.blockSignals(True)
            self._pin_btn.setChecked(is_pinned)
            pin_col = pal["accent"] if is_pinned else pal["text_muted"]
            self._pin_btn.setIcon(
                render_ui_icon("pin_filled" if is_pinned else "pin", size=14, color=pin_col)
            )
            self._pin_btn.blockSignals(False)
            self._bar.setVisible(True)
            self._bar.set_theme(is_dark)
            self._bar.set_state(device.battery_percent, device.status, animate=not initial)
        else:
            self._pct_lbl.setText(disp.primary_text)
            font_sz = 13.5 if len(disp.primary_text) >= 4 else 15
            self._pct_lbl.setStyleSheet(
                f"font-size: {font_sz}px; font-weight: 700; color: {accent.name()};"
            )
            self._pin_btn.setVisible(False)
            self._bar.setVisible(False)

        if disp.icon_name:
            self._status_ico.setPixmap(render_ui_pixmap(disp.icon_name, size=12, color=accent))
            self._status_ico.setVisible(True)
        else:
            self._status_ico.setVisible(False)

        self._status_lbl.setText(disp.status_text)
        self._status_lbl.setStyleSheet(
            f"font-size: 10.5px; color: {accent.name()}; font-weight: 600;"
        )

        self.is_selected = is_selected
        self.update()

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
        if self.is_selected == is_selected:
            return
        self.is_selected = is_selected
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

        fav_act = QAction(
            render_ui_icon("star_filled" if self.is_favorite else "star", 14, "#F59E0B" if self.is_favorite else ic_col),
            "取消列表置顶" if self.is_favorite else "置顶到列表顶部",
            menu,
        )
        fav_act.triggered.connect(
            lambda: self.favorite_toggled.emit(self.device.device_id, not self.is_favorite)
        )
        menu.addAction(fav_act)

        up_act = QAction(render_ui_icon("arrow_up", 14, ic_col), "上移一位", menu)
        up_act.triggered.connect(lambda: self.move_requested.emit(self.device.device_id, -1))
        menu.addAction(up_act)

        down_act = QAction(render_ui_icon("arrow_down", 14, ic_col), "下移一位", menu)
        down_act.triggered.connect(lambda: self.move_requested.emit(self.device.device_id, 1))
        menu.addAction(down_act)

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

        menu.addSeparator()
        hide_act = QAction(render_ui_icon("eye_off", 14, ic_col), "隐藏此设备", menu)
        hide_act.triggered.connect(lambda: self.hide_requested.emit(self.device.device_id))
        menu.addAction(hide_act)

        menu.exec(self.mapToGlobal(pos))
