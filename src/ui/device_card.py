"""v3.2.0 Round 2 minimal borderless sidebar device row matching PBM-UI-v32 design draft."""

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
from src.ui.brand_assets import get_device_illustration_pixmap
from src.ui.icons import render_ui_icon, render_ui_pixmap
from src.ui.theme import get_palette
from src.ui.widgets_animated import SegmentedBatteryIcon


class DeviceCard(QFrame):
    """Clean borderless peripheral row: large transparent product illustration + name + battery."""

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
        self.setMinimumHeight(76)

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
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 10, 14, 10)
        row.setSpacing(12)

        # Large floating transparent 3D product illustration (no box frame!)
        self._art_box = QLabel()
        self._art_box.setFixedSize(62, 56)
        self._art_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self._art_box)

        info_col = QVBoxLayout()
        info_col.setSpacing(5)
        info_col.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        title_row = QHBoxLayout()
        title_row.setSpacing(5)
        self._name_lbl = QLabel("")
        self._name_lbl.setStyleSheet("font-size: 14px; font-weight: 800;")
        title_row.addWidget(self._name_lbl)

        self._fav_ico = QLabel()
        self._fav_ico.setFixedSize(12, 12)
        self._fav_ico.setVisible(False)
        title_row.addWidget(self._fav_ico)
        title_row.addStretch()
        info_col.addLayout(title_row)

        bat_row = QHBoxLayout()
        bat_row.setSpacing(7)
        bat_row.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self._seg_icon = SegmentedBatteryIcon(width=34, height=16)
        bat_row.addWidget(self._seg_icon)

        self._wired_ico = QLabel()
        self._wired_ico.setFixedSize(16, 16)
        self._wired_ico.setVisible(False)
        bat_row.addWidget(self._wired_ico)

        self._pct_lbl = QLabel("")
        bat_row.addWidget(self._pct_lbl)

        self._pin_btn = QPushButton("")
        self._pin_btn.setProperty("btnRole", "icon")
        self._pin_btn.setCheckable(True)
        self._pin_btn.setFixedSize(22, 22)
        self._pin_btn.setIconSize(QSize(12, 12))
        self._pin_btn.setVisible(False)
        self._pin_btn.setToolTip("已置顶到系统托盘")
        self._pin_btn.clicked.connect(
            lambda checked: self.pin_toggled.emit(self.device.device_id, checked)
        )
        bat_row.addWidget(self._pin_btn)
        bat_row.addStretch()
        info_col.addLayout(bat_row)

        row.addLayout(info_col, stretch=1)

    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        is_dark = self.theme == "dark"
        card_rect = QRectF(self.rect()).adjusted(2.0, 2.0, -2.0, -2.0)

        if self.is_selected:
            fill = QColor("#262A4E") if is_dark else QColor("#DCDDF9")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(fill))
            p.drawRoundedRect(card_rect, 13.0, 13.0)
        elif self._hovered:
            fill = QColor("#1E223D") if is_dark else QColor("#E6E7F6")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(fill))
            p.drawRoundedRect(card_rect, 13.0, 13.0)
        else:
            # Subtle bottom hairline divider separating unselected rows
            line_col = QColor("#242947") if is_dark else QColor("#DFE2F0")
            p.setPen(QPen(line_col, 1.0))
            p.drawLine(
                QRectF(card_rect.left() + 14.0, card_rect.bottom(), card_rect.width() - 28.0, 0).topLeft(),
                QRectF(card_rect.right() - 14.0, card_rect.bottom(), 0, 0).topLeft(),
            )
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
        """Update row fields in place without recreating child widgets."""
        render_sig = (
            device.device_id,
            display_name,
            device.brand,
            device.category.value,
            device.connection.value,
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

        art_key = (device.category.value, custom_icon_path)
        if self._art_cache_key != art_key:
            self._art_cache_key = art_key
            self._art_box.setPixmap(
                get_device_illustration_pixmap(
                    device, width=60, height=54, custom_icon_path=custom_icon_path
                )
            )

        self._name_lbl.setText(display_name)
        self._name_lbl.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {pal['text']};")
        self._fav_ico.setVisible(is_favorite)
        if is_favorite:
            self._fav_ico.setPixmap(render_ui_pixmap("star_filled", size=12, color="#F59E0B"))

        self._seg_icon.set_theme(is_dark)
        self._seg_icon.set_state(device.battery_percent, device.status, is_online=device.is_online)

        if disp.show_bar and device.battery_percent is not None:
            self._seg_icon.setVisible(True)
            self._wired_ico.setVisible(False)
            pct_col = pal["danger"] if disp.is_warning else pal["text"]
            self._pct_lbl.setText(disp.primary_text)
            self._pct_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {pct_col};")
            self._pin_btn.setVisible(is_pinned)
            if is_pinned:
                self._pin_btn.setChecked(True)
                self._pin_btn.setIcon(render_ui_icon("pin_filled", size=12, color=pal["accent"]))
        elif disp.is_wired:
            self._seg_icon.setVisible(False)
            self._wired_ico.setVisible(True)
            self._wired_ico.setPixmap(render_ui_pixmap("plug", size=15, color=pal["text_muted"]))
            self._pct_lbl.setText("有线")
            self._pct_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {pal['text_muted']};")
            self._pin_btn.setVisible(False)
        else:
            self._seg_icon.setVisible(False)
            self._wired_ico.setVisible(False)
            self._pct_lbl.setText(disp.primary_text)
            self._pct_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {pal['text_muted']};")
            self._pin_btn.setVisible(False)

        self.is_selected = is_selected
        self.update()

    def _play_entrance(self, delay_ms: int) -> None:
        eff = QGraphicsOpacityEffect(self)
        eff.setOpacity(0.0)
        self.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(200)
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
            reset_ico_act = QAction(render_ui_icon("undo", 14, ic_col), "恢复默认插图", menu)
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
