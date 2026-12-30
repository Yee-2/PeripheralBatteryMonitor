"""v3.2.0 interactive sidebar peripheral card with Indigo-Blue selected fill and SegmentedBatteryIcon."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QBrush, QColor, QMouseEvent, QPainter, QPaintEvent, QPen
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
from src.models import DeviceInfo
from src.ui.brand_assets import get_device_visual_pixmap
from src.ui.icons import battery_color, render_ui_icon, render_ui_pixmap
from src.ui.theme import get_palette
from src.ui.widgets_animated import AnimatedProgressBar, SegmentedBatteryIcon


class DeviceCard(QFrame):
    """Selectable sidebar card representing a mouse, headset, or keyboard."""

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
        theme: str = "light",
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
        root.setContentsMargins(14, 11, 13, 10)
        root.setSpacing(7)

        top_row = QHBoxLayout()
        top_row.setSpacing(11)

        self._art_box = QLabel()
        self._art_box.setObjectName("DeviceArtBox")
        self._art_box.setFixedSize(46, 46)
        self._art_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top_row.addWidget(self._art_box)

        info_col = QVBoxLayout()
        info_col.setSpacing(3)

        title_row = QHBoxLayout()
        title_row.setSpacing(5)

        self._name_lbl = QLabel("")
        self._name_lbl.setStyleSheet("font-size: 13px; font-weight: 700;")
        title_row.addWidget(self._name_lbl)

        self._fav_ico = QLabel()
        self._fav_ico.setFixedSize(12, 12)
        self._fav_ico.setVisible(False)
        title_row.addWidget(self._fav_ico)
        title_row.addStretch()
        info_col.addLayout(title_row)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(5)
        self._status_ico = QLabel()
        self._status_ico.setFixedSize(11, 11)
        self._meta_lbl = QLabel("")
        self._meta_lbl.setProperty("role", "muted")
        meta_row.addWidget(self._status_ico)
        meta_row.addWidget(self._meta_lbl)
        meta_row.addStretch()
        info_col.addLayout(meta_row)

        # Compatibility labels kept minimal for existing attributes
        self._brand_lbl = QLabel("")
        self._brand_lbl.setVisible(False)
        self._conn_badge = QLabel("")
        self._conn_badge.setVisible(False)
        self._cat_badge = QLabel("")
        self._cat_badge.setVisible(False)
        self._proto_lbl = QLabel("")
        self._proto_lbl.setVisible(False)
        self._status_lbl = QLabel("")
        self._status_lbl.setVisible(False)

        top_row.addLayout(info_col, stretch=1)

        right_col = QVBoxLayout()
        right_col.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        right_col.setSpacing(3)

        val_row = QHBoxLayout()
        val_row.setSpacing(5)
        val_row.setAlignment(Qt.AlignmentFlag.AlignRight)

        self._pct_lbl = QLabel("")
        val_row.addWidget(self._pct_lbl)

        self._seg_icon = SegmentedBatteryIcon(width=34, height=16)
        val_row.addWidget(self._seg_icon)

        self._pin_btn = QPushButton("")
        self._pin_btn.setObjectName("PinButton")
        self._pin_btn.setCheckable(True)
        self._pin_btn.setFixedSize(24, 24)
        self._pin_btn.setIconSize(QSize(13, 13))
        self._pin_btn.setToolTip("置顶显示到系统托盘图标")
        self._pin_btn.clicked.connect(
            lambda checked: self.pin_toggled.emit(self.device.device_id, checked)
        )
        val_row.addWidget(self._pin_btn)

        right_col.addLayout(val_row)
        top_row.addLayout(right_col)
        root.addLayout(top_row)

        # Thin subtle progress bar matching clean v3.2.0 aesthetic
        self._bar = AnimatedProgressBar(height=3)
        root.addWidget(self._bar)

    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        is_dark = self.theme == "dark"
        card_rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        radius = 13.0

        if is_dark:
            if self.is_selected:
                bg = QColor("#26294D")
                border_col = QColor("#6D6CFF")
                border_w = 1.4
            elif self._hovered:
                bg = QColor("#202440")
                border_col = QColor("#3E4575")
                border_w = 1.1
            else:
                bg = QColor("#191C32")
                border_col = QColor("#282D4C")
                border_w = 1.0
        else:
            if self.is_selected:
                bg = QColor("#E5E5FA")
                border_col = QColor("#6D6CFF")
                border_w = 1.2
            elif self._hovered:
                bg = QColor("#F5F6FC")
                border_col = QColor("#CFD4EC")
                border_w = 1.0
            else:
                bg = QColor("#FFFFFF")
                border_col = QColor("#E4E7F4")
                border_w = 1.0

        p.setBrush(QBrush(bg))
        p.setPen(QPen(border_col, border_w))
        p.drawRoundedRect(card_rect, radius, radius)

        if self.is_selected:
            ind_col = QColor("#6D6CFF") if is_dark else QColor("#4645EB")
            ind_h = max(18.0, card_rect.height() - 26.0)
            ind_rect = QRectF(card_rect.left() + 4.5, card_rect.center().y() - ind_h / 2.0, 3.5, ind_h)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(ind_col))
            p.drawRoundedRect(ind_rect, 1.8, 1.8)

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
        theme: str = "light",
        initial: bool = False,
    ) -> None:
        """Update card fields in place without recreating child widgets or resetting animations."""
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

        is_dark = theme == "dark"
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

        art_key = (device.brand, device.category.value, custom_icon_path, is_dark)
        if self._art_cache_key != art_key:
            self._art_cache_key = art_key
            self._art_box.setPixmap(
                get_device_visual_pixmap(
                    device, size=40, custom_icon_path=custom_icon_path, is_dark=is_dark
                )
            )

        self._name_lbl.setText(display_name)
        self._fav_ico.setVisible(is_favorite)
        if is_favorite:
            self._fav_ico.setPixmap(render_ui_pixmap("star_filled", size=12, color="#F59E0B"))
        self._brand_lbl.setText(device.brand)
        self._conn_badge.setText(device.connection.label)
        self._cat_badge.setText(device.category.label)
        self._proto_lbl.setText(device.protocol or "")
        self._status_lbl.setText(disp.status_text)

        self._meta_lbl.setText(f"{device.connection.label} · {disp.status_text}")
        self._meta_lbl.setStyleSheet(
            f"font-size: 11px; color: {accent.name() if disp.is_warning else pal['text_muted']}; font-weight: 500;"
        )

        if disp.icon_name:
            self._status_ico.setPixmap(render_ui_pixmap(disp.icon_name, size=11, color=accent))
            self._status_ico.setVisible(True)
        else:
            self._status_ico.setVisible(False)

        self._seg_icon.set_theme(is_dark)
        self._seg_icon.set_state(device.battery_percent, device.status, is_online=device.is_online)

        if disp.show_bar and device.battery_percent is not None:
            self._pct_lbl.setText(disp.primary_text)
            self._pct_lbl.setStyleSheet(
                f"font-size: 16px; font-weight: 800; color: {accent.name()};"
            )
            self._seg_icon.setVisible(True)
            self._pin_btn.setVisible(disp.show_pin and (is_pinned or is_selected))
            self._pin_btn.blockSignals(True)
            self._pin_btn.setChecked(is_pinned)
            pin_col = pal["accent"] if is_pinned else pal["text_muted"]
            self._pin_btn.setIcon(
                render_ui_icon("pin_filled" if is_pinned else "pin", size=12, color=pin_col)
            )
            self._pin_btn.blockSignals(False)
            self._bar.setVisible(True)
            self._bar.set_theme(is_dark)
            self._bar.set_state(device.battery_percent, device.status, animate=not initial)
        else:
            self._pct_lbl.setText(disp.primary_text)
            font_sz = 12 if len(disp.primary_text) >= 4 else 14
            self._pct_lbl.setStyleSheet(
                f"font-size: {font_sz}px; font-weight: 700; color: {accent.name()};"
            )
            self._seg_icon.setVisible(not disp.is_unknown)
            self._pin_btn.setVisible(False)
            self._bar.setVisible(False)

        self.is_selected = is_selected
        self.update()

    def _play_entrance(self, delay_ms: int) -> None:
        eff = QGraphicsOpacityEffect(self)
        eff.setOpacity(0.0)
        self.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(220)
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
        if self.device.battery_percent is not None:
            self._pin_btn.setVisible(self.is_pinned or is_selected)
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
