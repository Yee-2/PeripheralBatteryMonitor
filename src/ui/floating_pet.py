"""Desktop Pet floating widget with edge docking, fixed coordinate mode, auto-peek, and full device popup."""

from __future__ import annotations

import math
import random
from typing import Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QGuiApplication,
    QMouseEvent,
    QPainter,
    QPaintEvent,
)
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.config import AppConfig, clone_config
from src.core.status import describe_device_battery
from src.models import BatteryStatus, DeviceInfo
from src.ui.brand_assets import get_device_visual_pixmap
from src.ui.icons import battery_color, connection_color, render_ui_icon, render_ui_pixmap
from src.ui.pet_battery_rail import (
    BatteryRailLayout,
    compute_battery_rail_layout,
    draw_battery_rail,
)
from src.ui.pet_renderer import (
    PetMood,
    PetRenderState,
    draw_cyber_pet,
)
from src.ui.theme import get_palette
from src.ui.widgets_animated import AnimatedProgressBar


# --- Pure geometry helpers (unit-testable across multi-monitor setups) ---


def clamp_rect_to_screen(win_rect: QRect, avail_rect: QRect, margin: int = 8) -> QPoint:
    """Clamp a window top-left coordinate so it stays completely inside `avail_rect`."""
    min_x = avail_rect.left() + margin
    max_x = max(min_x, avail_rect.right() - win_rect.width() - margin + 1)
    min_y = avail_rect.top() + margin
    max_y = max(min_y, avail_rect.bottom() - win_rect.height() - margin + 1)
    x = max(min_x, min(max_x, win_rect.x()))
    y = max(min_y, min(max_y, win_rect.y()))
    return QPoint(x, y)


def select_available_geometry_for_rect(
    win_rect: QRect,
    screens: list[tuple[QRect, QRect]],
    fallback_rect: QRect,
) -> QRect:
    """Choose the available geometry for the screen nearest a saved window rectangle."""
    if not screens:
        return fallback_rect

    center = win_rect.center()

    def distance_sq(screen: tuple[QRect, QRect]) -> int:
        geometry, _available = screen
        dx = max(geometry.left() - center.x(), 0, center.x() - geometry.right())
        dy = max(geometry.top() - center.y(), 0, center.y() - geometry.bottom())
        return dx * dx + dy * dy

    return min(screens, key=distance_sq)[1]


def compute_edge_snap_target(
    win_rect: QRect,
    avail_rect: QRect,
    *,
    forced_edge: Optional[str] = None,
    margin: int = 8,
) -> tuple[QPoint, str]:
    """Compute target top-left point snapping `win_rect` to the nearest edge of `avail_rect`."""
    d_left = abs(win_rect.left() - avail_rect.left())
    d_right = abs(avail_rect.right() - win_rect.right())
    d_top = abs(win_rect.top() - avail_rect.top())
    d_bottom = abs(avail_rect.bottom() - win_rect.bottom())

    edge = forced_edge or min(
        (("left", d_left), ("right", d_right), ("top", d_top), ("bottom", d_bottom)),
        key=lambda item: item[1],
    )[0]

    clamped = clamp_rect_to_screen(win_rect, avail_rect, margin=margin)

    if edge == "left":
        x = avail_rect.left() + margin
        y = clamped.y()
    elif edge == "right":
        x = avail_rect.right() - win_rect.width() - margin + 1
        y = clamped.y()
    elif edge == "top":
        x = clamped.x()
        y = avail_rect.top() + margin
    else:
        edge = "bottom"
        x = clamped.x()
        y = avail_rect.bottom() - win_rect.height() - margin + 1

    return QPoint(x, y), edge


def compute_popup_position(
    pet_rect: QRect,
    popup_size: QSize,
    avail_rect: QRect,
    gap: int = 10,
) -> QPoint:
    """Position the expanded device list popup inward from the pet without leaving `avail_rect`."""
    # Prefer left of pet if pet is on the right half of the screen
    if pet_rect.center().x() >= avail_rect.center().x():
        px = pet_rect.left() - popup_size.width() - gap
        if px < avail_rect.left() + 6:
            px = pet_rect.right() + gap
    else:
        px = pet_rect.right() + gap
        if px + popup_size.width() > avail_rect.right() - 6:
            px = pet_rect.left() - popup_size.width() - gap

    py = pet_rect.center().y() - popup_size.height() // 2
    py = max(avail_rect.top() + 8, min(avail_rect.bottom() - popup_size.height() - 8, py))
    px = max(avail_rect.left() + 8, min(avail_rect.right() - popup_size.width() - 8, px))
    return QPoint(px, py)


class _PetDeviceRow(QFrame):
    """Single device row inside the floating pet popup with zero-flicker progress bar."""

    clicked = pyqtSignal(str)

    def __init__(self, device: DeviceInfo, display_name: str, custom_icon: str, theme: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.device_id = device.device_id
        self.setObjectName("PetDeviceRow")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._art_key: Optional[tuple] = None
        self._build_ui()
        self.update_row(device, display_name=display_name, custom_icon=custom_icon, theme=theme, initial=True)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(8)
        self._ico = QLabel()
        self._ico.setFixedSize(30, 30)
        top.addWidget(self._ico)

        mid = QVBoxLayout()
        mid.setSpacing(2)
        self._name_lbl = QLabel("")
        self._name_lbl.setStyleSheet("font-size: 12px; font-weight: 700;")
        meta = QHBoxLayout()
        meta.setSpacing(5)
        self._conn_lbl = QLabel("")
        self._status_lbl = QLabel("")
        meta.addWidget(self._conn_lbl)
        meta.addWidget(self._status_lbl)
        meta.addStretch()
        mid.addWidget(self._name_lbl)
        mid.addLayout(meta)
        top.addLayout(mid, stretch=1)

        right = QHBoxLayout()
        right.setSpacing(4)
        self._state_ico = QLabel()
        self._state_ico.setFixedSize(12, 12)
        self._pct_lbl = QLabel("")
        right.addWidget(self._state_ico)
        right.addWidget(self._pct_lbl)
        top.addLayout(right)

        root.addLayout(top)
        self._bar = AnimatedProgressBar(height=4)
        root.addWidget(self._bar)

    def update_row(
        self,
        device: DeviceInfo,
        *,
        display_name: str,
        custom_icon: str,
        theme: str,
        initial: bool = False,
    ) -> None:
        is_dark = theme != "light"
        disp = describe_device_battery(device)
        accent = (
            QColor(get_palette(theme)["danger"])
            if disp.is_warning
            else (
                QColor(get_palette(theme)["text_muted"])
                if (disp.is_unknown or disp.is_offline)
                else battery_color(device.battery_percent, device.status)
            )
        )
        conn_col = connection_color(device.connection)
        pal = get_palette(theme)

        art_key = (device.brand, device.category.value, custom_icon, is_dark)
        if self._art_key != art_key:
            self._art_key = art_key
            self._ico.setPixmap(get_device_visual_pixmap(device, size=30, custom_icon_path=custom_icon, is_dark=is_dark))

        self._name_lbl.setText(display_name)
        self._name_lbl.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {pal['text']};")
        self._conn_lbl.setText(device.connection.label)
        self._conn_lbl.setStyleSheet(
            f"background-color: {conn_col.name()}; color: #FFFFFF; border-radius: 4px; padding: 1px 5px; font-size: 9.5px; font-weight: 600;"
        )
        self._status_lbl.setText(disp.status_text)
        self._status_lbl.setStyleSheet(f"font-size: 10px; color: {pal['text_muted']};")

        if disp.show_bar and device.battery_percent is not None:
            self._pct_lbl.setText(disp.primary_text)
            self._pct_lbl.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {accent.name()};")
            self._bar.setVisible(True)
            self._bar.set_theme(is_dark)
            self._bar.set_state(device.battery_percent, device.status, animate=not initial)
        else:
            self._pct_lbl.setText(disp.short_text)
            self._pct_lbl.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {accent.name()};")
            self._bar.setVisible(False)

        if disp.icon_name:
            self._state_ico.setPixmap(render_ui_pixmap(disp.icon_name, 12, accent))
            self._state_ico.setVisible(True)
        else:
            self._state_ico.setVisible(False)

        row_bg = "rgba(30, 41, 59, 0.72)" if is_dark else "rgba(241, 245, 249, 0.92)"
        row_bd = "rgba(51, 65, 85, 0.9)" if is_dark else "rgba(203, 213, 225, 0.95)"
        self.setStyleSheet(
            f"QFrame#PetDeviceRow {{ background-color: {row_bg}; border: 1px solid {row_bd}; border-radius: 10px; }}"
            f"QFrame#PetDeviceRow:hover {{ border-color: {pal['accent']}; }}"
        )

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.device_id)
        super().mousePressEvent(event)


class PetDevicePopup(QWidget):
    """Floating translucent device overview popup linked to FloatingPetWidget."""

    device_selected = pyqtSignal(str)
    toggle_mode_requested = pyqtSignal()
    toggle_keep_expanded_requested = pyqtSignal(bool)
    open_main_requested = pyqtSignal()
    close_pet_requested = pyqtSignal()
    mouse_entered = pyqtSignal()
    mouse_left = pyqtSignal()

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._devices: list[DeviceInfo] = []
        self._rows: dict[str, _PetDeviceRow] = {}
        self._empty_lbl: Optional[QLabel] = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(308)
        self._build_ui()
        self._apply_theme()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)

        self._card = QFrame()
        self._card.setObjectName("PetPopupCard")
        cl = QVBoxLayout(self._card)
        cl.setContentsMargins(12, 10, 12, 12)
        cl.setSpacing(8)

        # Mini header toolbar
        hdr = QHBoxLayout()
        hdr.setSpacing(5)
        self._title_lbl = QLabel("外设电量状态")
        hdr.addWidget(self._title_lbl, stretch=1)

        self._keep_btn = QPushButton()
        self._keep_btn.setCheckable(True)
        self._keep_btn.setFixedSize(26, 26)
        self._keep_btn.setIconSize(QSize(13, 13))
        self._keep_btn.setToolTip("常驻展开设备列表")
        self._keep_btn.clicked.connect(self.toggle_keep_expanded_requested.emit)
        hdr.addWidget(self._keep_btn)

        self._mode_btn = QPushButton()
        self._mode_btn.setFixedSize(26, 26)
        self._mode_btn.setIconSize(QSize(13, 13))
        self._mode_btn.setToolTip("切换：贴靠边缘 / 固定位置")
        self._mode_btn.clicked.connect(self.toggle_mode_requested.emit)
        hdr.addWidget(self._mode_btn)

        self._open_btn = QPushButton()
        self._open_btn.setFixedSize(26, 26)
        self._open_btn.setIconSize(QSize(13, 13))
        self._open_btn.setToolTip("打开主监控窗口")
        self._open_btn.clicked.connect(self.open_main_requested.emit)
        hdr.addWidget(self._open_btn)

        self._close_btn = QPushButton()
        self._close_btn.setFixedSize(26, 26)
        self._close_btn.setIconSize(QSize(13, 13))
        self._close_btn.setToolTip("关闭桌面宠物悬浮窗")
        self._close_btn.clicked.connect(self.close_pet_requested.emit)
        hdr.addWidget(self._close_btn)

        cl.addLayout(hdr)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._list_host = QWidget()
        self._list_host.setStyleSheet("background: transparent;")
        self._list_layout = QVBoxLayout(self._list_host)
        self._list_layout.setContentsMargins(0, 0, 2, 0)
        self._list_layout.setSpacing(6)
        self._list_layout.addStretch()
        self._scroll.setWidget(self._list_host)
        cl.addWidget(self._scroll)

        outer.addWidget(self._card)

    def _apply_theme(self) -> None:
        is_dark = self._config.theme != "light"
        pal = get_palette(self._config.theme)
        bg = "rgba(15, 23, 42, 240)" if is_dark else "rgba(255, 255, 255, 246)"
        bd = "rgba(56, 189, 248, 0.45)" if is_dark else "rgba(2, 132, 199, 0.35)"
        self._card.setStyleSheet(
            f"QFrame#PetPopupCard {{ background-color: {bg}; border: 1.5px solid {bd}; border-radius: 14px; }}"
        )
        self._title_lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {pal['text']};")

        btn_bg = "rgba(30, 41, 59, 0.8)" if is_dark else "#F1F5F9"
        btn_bd = "#334155" if is_dark else "#CBD5E1"
        btn_qss = (
            f"QPushButton {{ background-color: {btn_bg}; border: 1px solid {btn_bd}; border-radius: 7px; padding: 0; }}"
            f"QPushButton:hover {{ border-color: {pal['accent']}; }}"
            f"QPushButton:checked {{ background-color: rgba(14, 165, 233, 0.24); border-color: {pal['accent']}; }}"
        )
        for b in (self._keep_btn, self._mode_btn, self._open_btn, self._close_btn):
            b.setStyleSheet(btn_qss)

        ic = pal["text_secondary"]
        self._keep_btn.blockSignals(True)
        self._keep_btn.setChecked(self._config.floating_pet_keep_expanded)
        self._keep_btn.blockSignals(False)
        self._keep_btn.setIcon(
            render_ui_icon(
                "pin_filled" if self._config.floating_pet_keep_expanded else "pin",
                13,
                pal["accent"] if self._config.floating_pet_keep_expanded else ic,
            )
        )
        mode_icon = "dock_edge" if self._config.floating_pet_mode == "edge_dock" else "lock"
        self._mode_btn.setIcon(render_ui_icon(mode_icon, 13, ic))
        self._mode_btn.setToolTip(
            "当前：贴靠边缘（点击切换为固定位置）"
            if self._config.floating_pet_mode == "edge_dock"
            else "当前：固定位置（点击切换为屏幕边缘贴靠）"
        )
        self._open_btn.setIcon(render_ui_icon("open_window", 13, ic))
        self._close_btn.setIcon(render_ui_icon("close", 13, ic))

    def update_config(self, config: AppConfig) -> None:
        self._config = config
        self._apply_theme()
        if self._config.floating_pet_enabled:
            self.update_devices(self._devices)
        else:
            self.clear_devices()

    def update_devices(self, devices: list[DeviceInfo]) -> None:
        self._devices = list(devices)
        self._title_lbl.setText(f"外设电量 · {len(devices)} 台")

        if not devices:
            for did, row in list(self._rows.items()):
                self._list_layout.removeWidget(row)
                row.deleteLater()
                self._rows.pop(did, None)
            if self._empty_lbl is None:
                lbl = QLabel("暂未检测到外设\n请确认接收器或蓝牙已连接")
                lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                lbl.setStyleSheet(f"color: {get_palette(self._config.theme)['text_muted']}; font-size: 11.5px; padding: 18px 8px;")
                self._empty_lbl = lbl
                self._list_layout.insertWidget(0, lbl)
            self._adjust_popup_height(1)
            return

        if self._empty_lbl is not None:
            self._list_layout.removeWidget(self._empty_lbl)
            self._empty_lbl.deleteLater()
            self._empty_lbl = None

        target_set = {d.device_id for d in devices}
        for did in list(self._rows.keys()):
            if did not in target_set:
                row = self._rows.pop(did)
                self._list_layout.removeWidget(row)
                row.deleteLater()

        for idx, dev in enumerate(devices):
            disp = self._config.custom_names.get(dev.device_id, dev.name)
            ico = self._config.custom_icons.get(dev.device_id, "")
            existing = self._rows.get(dev.device_id)
            if existing is not None:
                existing.update_row(
                    dev,
                    display_name=disp,
                    custom_icon=ico,
                    theme=self._config.theme,
                    initial=False,
                )
                if self._list_layout.indexOf(existing) != idx:
                    self._list_layout.removeWidget(existing)
                    self._list_layout.insertWidget(idx, existing)
            else:
                row = _PetDeviceRow(dev, disp, ico, self._config.theme)
                row.clicked.connect(self.device_selected.emit)
                self._rows[dev.device_id] = row
                self._list_layout.insertWidget(idx, row)

        self._adjust_popup_height(len(devices))

    def clear_devices(self) -> None:
        """Release popup rows while the desktop pet is disabled."""
        self._devices.clear()
        self._title_lbl.setText("外设电量")
        for row in self._rows.values():
            self._list_layout.removeWidget(row)
            row.deleteLater()
        self._rows.clear()
        if self._empty_lbl is not None:
            self._list_layout.removeWidget(self._empty_lbl)
            self._empty_lbl.deleteLater()
            self._empty_lbl = None
        self._adjust_popup_height(0)

    def _adjust_popup_height(self, count: int) -> None:
        visible_rows = max(1, min(5, count))
        row_h = 64 if count > 0 else 72
        target_h = 58 + visible_rows * row_h
        self.setFixedHeight(min(400, target_h))

    def row_count(self) -> int:
        return len(self._rows)

    def enterEvent(self, event) -> None:
        self.mouse_entered.emit()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.mouse_left.emit()
        super().leaveEvent(event)


class FloatingPetWidget(QWidget):
    """Desktop Pet floating window with edge docking, fixed coordinate mode, auto-peek, and full device popup."""

    device_selected = pyqtSignal(str)
    open_main_requested = pyqtSignal()
    refresh_requested = pyqtSignal()
    close_requested = pyqtSignal()
    config_changed = pyqtSignal(object)  # AppConfig

    BASE_WIDTH = 96
    BASE_HEIGHT = 114
    ACTIVE_ANIMATION_INTERVAL_MS = 33

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = clone_config(config)
        self._devices: list[DeviceInfo] = []
        self._phase = 0.0
        self._blink_factor = 0.0
        self._gaze_x = 0.0
        self._gaze_y = 0.0
        self._hovered = False
        self._dragging = False
        self._drag_moved = False
        self._drag_offset = QPoint()
        self._suppress_next_click_release = False
        self._compact_mode = False
        self._full_size = QSize(self.BASE_WIDTH, self.BASE_HEIGHT)
        self._rail_layout: BatteryRailLayout = compute_battery_rail_layout(
            self._config.floating_pet_dock_edge,
            0,
            QSize(self.BASE_WIDTH, self.BASE_HEIGHT),
            self._config.floating_pet_scale,
        )
        self._bounce_ticks = 0

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        self._popup = PetDevicePopup(self._config)
        self._popup.device_selected.connect(self.device_selected.emit)
        self._popup.toggle_mode_requested.connect(self._toggle_dock_mode)
        self._popup.toggle_keep_expanded_requested.connect(self._set_keep_expanded)
        self._popup.open_main_requested.connect(self.open_main_requested.emit)
        self._popup.close_pet_requested.connect(self.close_requested.emit)
        self._popup.mouse_entered.connect(self._on_hover_area_enter)
        self._popup.mouse_left.connect(self._on_hover_area_leave)

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(self.ACTIVE_ANIMATION_INTERVAL_MS)
        self._anim_timer.timeout.connect(self._tick_animation)

        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        hints = QGuiApplication.styleHints()
        self._click_timer.setInterval(hints.mouseDoubleClickInterval() if hints is not None else 400)
        self._click_timer.timeout.connect(self._handle_single_click)

        self._blink_timer = QTimer(self)
        self._blink_timer.setSingleShot(True)
        self._blink_timer.timeout.connect(self._start_blink)

        self._blink_close_timer = QTimer(self)
        self._blink_close_timer.setSingleShot(True)
        self._blink_close_timer.setInterval(120)
        self._blink_close_timer.timeout.connect(self._finish_blink)

        self._hover_close_timer = QTimer(self)
        self._hover_close_timer.setSingleShot(True)
        self._hover_close_timer.setInterval(320)
        self._hover_close_timer.timeout.connect(self._maybe_hide_popup)

        self._peek_timer = QTimer(self)
        self._peek_timer.setSingleShot(True)
        self._peek_timer.setInterval(1500)
        self._peek_timer.timeout.connect(self._enter_peek)

        self._pos_anim = QPropertyAnimation(self, b"pos", self)
        self._pos_anim.setDuration(220)
        self._pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._pos_anim.valueChanged.connect(lambda _v: self._reposition_popup_if_visible())

        self._apply_geometry_settings()
        self._restore_position()

        app = QGuiApplication.instance()
        if app is not None:
            for scr in app.screens():
                scr.availableGeometryChanged.connect(self._on_screen_changed)

    def _current_avail_rect(self) -> QRect:
        screen = QGuiApplication.screenAt(self.frameGeometry().center())
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        return screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1040)

    def _apply_geometry_settings(self) -> None:
        scale = max(0.8, min(1.4, float(self._config.floating_pet_scale)))
        self._full_size = QSize(
            int(round(self.BASE_WIDTH * scale)),
            int(round(self.BASE_HEIGHT * scale)),
        )
        if self._compact_mode:
            self._update_compact_geometry(animate=False)
        else:
            self.setFixedSize(self._full_size)
        self.setWindowOpacity(max(0.4, min(1.0, float(self._config.floating_pet_opacity))))

    def _restore_position(self) -> None:
        if self._config.floating_pet_x == -1 and self._config.floating_pet_y == -1:
            # First-run default: bottom-right, while preserving the selected dock edge.
            primary = QGuiApplication.primaryScreen()
            avail = primary.availableGeometry() if primary is not None else self._current_avail_rect()
            x = avail.right() - self.width() - 8
            y = avail.bottom() - self.height() - 56
            initial_rect = QRect(x, y, self.width(), self.height())
            if self._config.floating_pet_mode == "edge_dock":
                target, edge = compute_edge_snap_target(
                    initial_rect,
                    avail,
                    forced_edge=self._config.floating_pet_dock_edge,
                )
                self._config.floating_pet_dock_edge = edge
            else:
                target = clamp_rect_to_screen(initial_rect, avail)
            self.move(target)
            self._config.floating_pet_x = target.x()
            self._config.floating_pet_y = target.y()
            return

        rect = QRect(self._config.floating_pet_x, self._config.floating_pet_y, self.width(), self.height())
        app = QGuiApplication.instance()
        screens = (
            [(screen.geometry(), screen.availableGeometry()) for screen in app.screens()]
            if app is not None
            else []
        )
        primary = QGuiApplication.primaryScreen()
        fallback = primary.availableGeometry() if primary is not None else self._current_avail_rect()
        avail = select_available_geometry_for_rect(rect, screens, fallback)
        if self._config.floating_pet_mode == "edge_dock":
            target, edge = compute_edge_snap_target(
                rect,
                avail,
                forced_edge=self._config.floating_pet_dock_edge,
            )
            self._config.floating_pet_dock_edge = edge
            self.move(target)
        else:
            self.move(clamp_rect_to_screen(rect, avail))

    def _on_screen_changed(self, _rect: QRect) -> None:
        if not self._config.floating_pet_enabled:
            return
        if self._compact_mode:
            self._update_compact_geometry(animate=False)
            self._reposition_popup_if_visible()
            return
        avail = self._current_avail_rect()
        if self._config.floating_pet_mode == "edge_dock":
            target, edge = compute_edge_snap_target(
                self.frameGeometry(),
                avail,
                forced_edge=self._config.floating_pet_dock_edge,
            )
            self._config.floating_pet_dock_edge = edge
            self.move(target)
        else:
            self.move(clamp_rect_to_screen(self.frameGeometry(), avail))
        self._reposition_popup_if_visible()

    def update_config(self, config: AppConfig) -> None:
        old_enabled = self._config.floating_pet_enabled
        old_mode = self._config.floating_pet_mode
        old_auto_peek = self._config.floating_pet_auto_peek
        old_keep = self._config.floating_pet_keep_expanded
        old_scale = self._config.floating_pet_scale
        self._config = clone_config(config)
        self._apply_geometry_settings()
        self._popup.update_config(self._config)

        if self._config.floating_pet_enabled != old_enabled:
            self.set_enabled(self._config.floating_pet_enabled)

        if old_mode != self._config.floating_pet_mode:
            if self._config.floating_pet_enabled and self._config.floating_pet_mode == "edge_dock":
                self._snap_to_nearest_edge(animate=True)
            elif self._compact_mode:
                self._exit_peek()
        elif not self._config.floating_pet_auto_peek and self._compact_mode:
            self._exit_peek()

        peek_enabled = (
            self._config.floating_pet_enabled
            and self._config.floating_pet_auto_peek
            and self._config.floating_pet_mode == "edge_dock"
            and not self._hovered
        )
        if peek_enabled:
            if old_auto_peek != self._config.floating_pet_auto_peek or not self._peek_timer.isActive():
                self._peek_timer.start()
        else:
            self._peek_timer.stop()

        if old_keep != self._config.floating_pet_keep_expanded:
            if self._config.floating_pet_enabled and self._config.floating_pet_keep_expanded and self.isVisible():
                self._exit_peek()
                self._show_popup()
            elif not self._config.floating_pet_keep_expanded and not self._hovered:
                self._popup.hide()

        if old_scale != self._config.floating_pet_scale and self._config.floating_pet_enabled:
            self._restore_position()

        self.update()

    def set_enabled(self, enabled: bool) -> None:
        if enabled:
            if self._compact_mode:
                self._set_compact_mode(False, animate=False)
            self._apply_geometry_settings()
            self._restore_position()
            self._popup.update_devices(self._devices)
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self._update_animation_interval()
            self.show()
            self.raise_()
            if self._config.floating_pet_keep_expanded:
                self._show_popup()
        else:
            self._anim_timer.stop()
            self._click_timer.stop()
            self._hover_close_timer.stop()
            self._peek_timer.stop()
            self._blink_timer.stop()
            self._blink_close_timer.stop()
            self._blink_factor = 0.0
            if self._compact_mode:
                self._set_compact_mode(False, animate=False)
            self._popup.hide()
            self._popup.clear_devices()
            self._hovered = False
            self._dragging = False
            self._drag_moved = False
            self._update_animation_interval()
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.hide()

    def _pet_visible_devices(self) -> list[DeviceInfo]:
        allowed = set(self._config.pet_device_ids)
        if not allowed:
            return list(self._devices)
        return [d for d in self._devices if d.device_id in allowed]

    def update_devices(self, devices: list[DeviceInfo]) -> None:
        self._devices = list(devices)
        if self._config.floating_pet_enabled:
            self._popup.update_devices(self._pet_visible_devices())
            if self._compact_mode:
                self._update_compact_geometry(animate=False)
            self._reposition_popup_if_visible()
            self.update()

    def current_mood(self) -> PetMood:
        if self._dragging:
            return PetMood.DRAGGING
        if self._bounce_ticks > 0:
            return PetMood.BOUNCING

        online_devices = [d for d in self._devices if d.is_online]
        online_bat = [d for d in online_devices if d.battery_percent is not None]
        if any(d.status == BatteryStatus.CHARGING for d in online_devices):
            return PetMood.CHARGING

        for d in online_bat:
            thresh = int(
                self._config.device_low_thresholds.get(
                    d.device_id, self._config.low_battery_threshold
                )
            )
            if d.battery_percent is not None and d.battery_percent <= thresh:
                return PetMood.LOW_BATTERY

        if not self._devices or all(d.status == BatteryStatus.SLEEPING for d in self._devices):
            return PetMood.SLEEPING
        if not online_devices:
            return PetMood.OFFLINE
        if all(d.status == BatteryStatus.SLEEPING for d in online_devices):
            return PetMood.SLEEPING

        bat_vals = [d.battery_percent for d in online_bat if d.battery_percent is not None]
        if not bat_vals or min(bat_vals) <= 50:
            return PetMood.CALM
        return PetMood.HAPPY

    def _build_render_state(self) -> PetRenderState:
        mood = self.current_mood()
        online_bat = [
            d for d in self._devices if d.is_online and d.battery_percent is not None
        ]
        lowest_dev = min(
            online_bat,
            key=lambda d: d.battery_percent if d.battery_percent is not None else 999,
        ) if online_bat else None
        lowest_pct = lowest_dev.battery_percent if lowest_dev else None
        charging_cnt = sum(1 for d in self._devices if d.is_online and d.status == BatteryStatus.CHARGING)

        online_devices = [d for d in self._devices if d.is_online]
        if lowest_dev is not None and lowest_pct is not None:
            accent = battery_color(lowest_pct, lowest_dev.status)
            summary = f"{lowest_pct}%" if charging_cnt == 0 else f"⚡ {lowest_pct}%"
        elif self._devices and all(d.status == BatteryStatus.SLEEPING for d in self._devices):
            accent = QColor("#94A3B8")
            summary = "休眠"
        elif self._devices and not online_devices:
            accent = QColor("#94A3B8")
            summary = "离线"
        elif self._devices:
            accent = QColor("#38BDF8")
            summary = "--"
        else:
            accent = QColor("#94A3B8")
            summary = "休眠"

        if charging_cnt > 0:
            accent = QColor("#10B981")

        return PetRenderState(
            mood=mood,
            lowest_percent=lowest_pct,
            charging_count=charging_cnt,
            online_count=len(online_devices),
            phase=self._phase,
            blink_factor=self._blink_factor,
            gaze_x=self._gaze_x,
            gaze_y=self._gaze_y,
            hovered=self._hovered,
            is_dark_theme=self._config.theme != "light",
            accent_color=accent,
            summary_text=summary,
            opacity=1.0,
        )

    def _tick_animation(self) -> None:
        self._phase = (self._phase + 0.08) % math.tau
        if self._bounce_ticks > 0:
            self._bounce_ticks -= 1
            if self._bounce_ticks == 0:
                self._update_animation_interval()
        self.update()

    def _update_animation_interval(self) -> None:
        should_run = (
            self._config.floating_pet_enabled
            and not self._config.low_power_mode
            and self.isVisible()
            and not self._compact_mode
            and (self._hovered or self._dragging or self._bounce_ticks > 0)
        )
        if should_run:
            if self._anim_timer.interval() != self.ACTIVE_ANIMATION_INTERVAL_MS:
                self._anim_timer.setInterval(self.ACTIVE_ANIMATION_INTERVAL_MS)
            if not self._anim_timer.isActive():
                self._anim_timer.start()
        else:
            self._anim_timer.stop()

    def _schedule_next_blink(self) -> None:
        if (
            self._config.floating_pet_enabled
            and not self._config.low_power_mode
            and self.isVisible()
            and not self._compact_mode
        ):
            self._blink_timer.start(random.randint(3500, 6000))

    def _start_blink(self) -> None:
        if not self._config.floating_pet_enabled or not self.isVisible() or self._compact_mode:
            return
        self._blink_factor = 1.0
        self.update()
        self._blink_close_timer.start()

    def _finish_blink(self) -> None:
        self._blink_factor = 0.0
        self.update()
        self._schedule_next_blink()

    def _handle_single_click(self) -> None:
        if not self._config.floating_pet_enabled or not self.isVisible() or self._dragging:
            return
        self._bounce_ticks = 14
        self._update_animation_interval()
        self.update()

    def showEvent(self, event) -> None:
        if self._config.floating_pet_enabled:
            self._update_animation_interval()
            self._schedule_next_blink()
        else:
            self._anim_timer.stop()
            self._blink_timer.stop()
        if (
            self._config.floating_pet_enabled
            and self._config.floating_pet_auto_peek
            and self._config.floating_pet_mode == "edge_dock"
            and not self._hovered
        ):
            self._peek_timer.start()
        else:
            self._peek_timer.stop()
        super().showEvent(event)

    def hideEvent(self, event) -> None:
        self._anim_timer.stop()
        self._click_timer.stop()
        self._hover_close_timer.stop()
        self._peek_timer.stop()
        self._blink_timer.stop()
        self._blink_close_timer.stop()
        self._blink_factor = 0.0
        self._popup.hide()
        super().hideEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        rect = QRectF(0, 0, float(self.width()), float(self.height()))
        if self._compact_mode:
            draw_battery_rail(p, rect, self._pet_visible_devices(), self._rail_layout, self._config.theme)
        else:
            draw_cyber_pet(p, rect, self._build_render_state())
        p.end()

    def _on_hover_area_enter(self) -> None:
        self._hover_close_timer.stop()

    def _on_hover_area_leave(self) -> None:
        if not self._config.floating_pet_keep_expanded:
            self._hover_close_timer.start()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._update_gaze(self.mapFromGlobal(QCursor.pos()))
        self._update_animation_interval()
        self._hover_close_timer.stop()
        self._peek_timer.stop()
        if self._compact_mode:
            self._exit_peek()
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._gaze_x = 0.0
        self._gaze_y = 0.0
        self._update_animation_interval()
        if not self._config.floating_pet_keep_expanded:
            self._hover_close_timer.start()
        if self._config.floating_pet_auto_peek and self._config.floating_pet_mode == "edge_dock" and not self._dragging:
            self._peek_timer.start()
        else:
            self._peek_timer.stop()
        self.update()
        super().leaveEvent(event)

    def _show_popup(self) -> None:
        if not self._config.floating_pet_enabled or not self.isVisible() or self._dragging:
            return
        self._popup.update_devices(self._pet_visible_devices())
        self._reposition_popup_if_visible(force=True)
        self._popup.show()
        self._popup.raise_()

    def _reposition_popup_if_visible(self, force: bool = False) -> None:
        if not force and not self._popup.isVisible():
            return
        avail = self._current_avail_rect()
        pos = compute_popup_position(self.frameGeometry(), self._popup.size(), avail)
        self._popup.move(pos)

    def _maybe_hide_popup(self) -> None:
        if self._config.floating_pet_keep_expanded:
            return
        if not self._hovered and not self._popup.underMouse():
            self._popup.hide()
            if (
                self._config.floating_pet_enabled
                and self._config.floating_pet_auto_peek
                and self._config.floating_pet_mode == "edge_dock"
                and not self._dragging
            ):
                self._peek_timer.start()

    def _enter_peek(self) -> None:
        if (
            not self._config.floating_pet_auto_peek
            or self._config.floating_pet_mode != "edge_dock"
            or self._config.floating_pet_keep_expanded
            or self._hovered
            or self._dragging
            or self._popup.isVisible()
        ):
            return
        self._set_compact_mode(True)

    def _exit_peek(self) -> None:
        self._set_compact_mode(False)

    def _update_compact_geometry(self, *, animate: bool = True) -> None:
        if not self._compact_mode:
            return
        avail = self._current_avail_rect()
        layout_bounds = QSize(max(1, avail.width() - 16), max(1, avail.height() - 16))
        self._rail_layout = compute_battery_rail_layout(
            self._config.floating_pet_dock_edge,
            len(self._pet_visible_devices()),
            layout_bounds,
            self._config.floating_pet_scale,
            layout_mode=self._config.pet_rail_layout,
        )
        self.setFixedSize(self._rail_layout.size)
        rect = QRect(self.pos(), self.size())
        if self._config.floating_pet_mode == "edge_dock":
            target, edge = compute_edge_snap_target(
                rect,
                avail,
                forced_edge=self._config.floating_pet_dock_edge,
            )
            self._config.floating_pet_dock_edge = edge
        else:
            target = clamp_rect_to_screen(rect, avail)
        if animate and self.isVisible():
            self._animate_move(target)
        else:
            self.move(target)
        self.update()

    def _set_compact_mode(self, enabled: bool, *, animate: bool = True) -> None:
        enabled = bool(enabled)
        if enabled and (
            not self._config.floating_pet_enabled
            or not self._config.floating_pet_auto_peek
            or self._config.floating_pet_mode != "edge_dock"
            or self._config.floating_pet_keep_expanded
        ):
            return
        if enabled == self._compact_mode:
            if enabled:
                self._update_compact_geometry(animate=animate)
            return

        self._pos_anim.stop()
        self._compact_mode = enabled
        if enabled:
            self._anim_timer.stop()
            self._blink_timer.stop()
            self._blink_close_timer.stop()
            self._blink_factor = 0.0
            self._update_compact_geometry(animate=animate)
            return

        self.setFixedSize(self._full_size)
        avail = self._current_avail_rect()
        rect = QRect(self.pos(), self.size())
        if self._config.floating_pet_mode == "edge_dock":
            target, edge = compute_edge_snap_target(
                rect,
                avail,
                forced_edge=self._config.floating_pet_dock_edge,
            )
            self._config.floating_pet_dock_edge = edge
        else:
            target = clamp_rect_to_screen(rect, avail)
        if animate and self.isVisible():
            self._animate_move(target)
        else:
            self.move(target)
        self._schedule_next_blink()
        self._update_animation_interval()
        self.update()

    def _animate_move(self, target: QPoint) -> None:
        self._pos_anim.stop()
        self._pos_anim.setStartValue(self.pos())
        self._pos_anim.setEndValue(target)
        self._pos_anim.start()

    def _snap_to_nearest_edge(self, animate: bool = True) -> None:
        avail = self._current_avail_rect()
        target, edge = compute_edge_snap_target(self.frameGeometry(), avail)
        self._config.floating_pet_dock_edge = edge
        self._config.floating_pet_x = target.x()
        self._config.floating_pet_y = target.y()
        if animate:
            self._animate_move(target)
        else:
            self.move(target)
        self.config_changed.emit(self._config)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._config.floating_pet_enabled:
            event.ignore()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._click_timer.stop()
            self._drag_moved = False
            if not self._config.floating_pet_lock_pos:
                self._dragging = True
                self._update_animation_interval()
                self._pos_anim.stop()
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                self.update()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self._config.floating_pet_enabled:
            event.ignore()
            return
        if self._hovered:
            self._update_gaze(event.position())
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            target = event.globalPosition().toPoint() - self._drag_offset
            if (target - self.pos()).manhattanLength() > 3:
                self._drag_moved = True
            self.move(target)
            self._reposition_popup_if_visible()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if not self._config.floating_pet_enabled:
            event.ignore()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            was_dragging = self._dragging
            self._dragging = False
            self._update_animation_interval()
            if was_dragging and self._drag_moved:
                if self._config.floating_pet_mode == "edge_dock":
                    self._snap_to_nearest_edge(animate=True)
                else:
                    clamped = clamp_rect_to_screen(self.frameGeometry(), self._current_avail_rect())
                    self.move(clamped)
                    self._config.floating_pet_x = clamped.x()
                    self._config.floating_pet_y = clamped.y()
                    self.config_changed.emit(self._config)
            else:
                if self._suppress_next_click_release:
                    self._suppress_next_click_release = False
                else:
                    self._click_timer.start()
            self.update()
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if not self._config.floating_pet_enabled or event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        self._click_timer.stop()
        self._suppress_next_click_release = True
        self._bounce_ticks = 0
        self._update_animation_interval()
        self._show_popup()
        self.update()
        event.accept()

    def _update_gaze(self, point) -> None:
        if not self.width() or not self.height():
            return
        self._gaze_x = max(-1.0, min(1.0, (float(point.x()) - self.width() / 2) / (self.width() * 0.42)))
        self._gaze_y = max(-1.0, min(1.0, (float(point.y()) - self.height() * 0.38) / (self.height() * 0.3)))
        self.update()

    def _toggle_dock_mode(self) -> None:
        if self._config.floating_pet_mode == "edge_dock":
            self._config.floating_pet_mode = "fixed"
            self._peek_timer.stop()
            self._exit_peek()
            clamped = clamp_rect_to_screen(self.frameGeometry(), self._current_avail_rect())
            self._config.floating_pet_x = clamped.x()
            self._config.floating_pet_y = clamped.y()
            self.move(clamped)
            self._popup.update_config(self._config)
            self.config_changed.emit(self._config)
        else:
            self._config.floating_pet_mode = "edge_dock"
            self._popup.update_config(self._config)
            self._snap_to_nearest_edge(animate=True)
            if self._config.floating_pet_auto_peek and not self._hovered:
                self._peek_timer.start()

    def _set_keep_expanded(self, keep: bool) -> None:
        self._config.floating_pet_keep_expanded = bool(keep)
        self._popup.update_config(self._config)
        self.config_changed.emit(self._config)
        if keep:
            self._show_popup()
        else:
            self._popup.hide()

    def _set_lock_pos(self, locked: bool) -> None:
        self._config.floating_pet_lock_pos = bool(locked)
        self.config_changed.emit(self._config)

    def _set_auto_peek(self, enabled: bool) -> None:
        self._config.floating_pet_auto_peek = bool(enabled)
        if enabled and self._config.floating_pet_mode == "edge_dock" and not self._hovered:
            self._peek_timer.start()
        else:
            self._peek_timer.stop()
            if not enabled and self._compact_mode:
                self._exit_peek()
        self.config_changed.emit(self._config)

    def _set_opacity(self, val: float) -> None:
        self._config.floating_pet_opacity = max(0.4, min(1.0, float(val)))
        self._apply_geometry_settings()
        self.config_changed.emit(self._config)

    def _set_scale(self, val: float) -> None:
        self._config.floating_pet_scale = max(0.8, min(1.4, float(val)))
        self._apply_geometry_settings()
        self._restore_position()
        self.config_changed.emit(self._config)

    def _show_context_menu(self, pos) -> None:
        pal = get_palette(self._config.theme)
        ic = pal["text_secondary"]
        menu = QMenu(self)

        open_act = QAction(render_ui_icon("open_window", 14, ic), "打开主监控窗口", menu)
        open_act.triggered.connect(self.open_main_requested.emit)
        menu.addAction(open_act)

        refresh_act = QAction(render_ui_icon("refresh", 14, ic), "立即刷新电量", menu)
        refresh_act.triggered.connect(self.refresh_requested.emit)
        menu.addAction(refresh_act)

        if not self._config.floating_pet_enabled:
            menu.addSeparator()
            show_pet_act = QAction(
                render_ui_icon("pet", 14, ic),
                "开启桌宠",
                menu,
            )
            show_pet_act.triggered.connect(self._request_pet_enabled)
            menu.addAction(show_pet_act)
            menu.exec(self.mapToGlobal(pos))
            return

        menu.addSeparator()

        is_dock = self._config.floating_pet_mode == "edge_dock"
        mode_act = QAction(
            render_ui_icon("dock_edge", 14, ic),
            "切换为固定屏幕位置" if is_dock else "切换为屏幕边缘贴靠",
            menu,
        )
        mode_act.triggered.connect(self._toggle_dock_mode)
        menu.addAction(mode_act)

        lock_act = QAction(
            render_ui_icon("lock" if self._config.floating_pet_lock_pos else "unlock", 14, ic),
            "锁定位置（防止误拖）",
            menu,
        )
        lock_act.setCheckable(True)
        lock_act.setChecked(self._config.floating_pet_lock_pos)
        lock_act.triggered.connect(self._set_lock_pos)
        menu.addAction(lock_act)

        peek_act = QAction("贴边自动收起桌宠", menu)
        peek_act.setToolTip("收起后仅显示设备电量条，悬停电量条恢复完整桌宠")
        peek_act.setCheckable(True)
        peek_act.setEnabled(is_dock)
        peek_act.setChecked(self._config.floating_pet_auto_peek)
        peek_act.triggered.connect(self._set_auto_peek)
        menu.addAction(peek_act)

        keep_act = QAction("常驻展开设备列表", menu)
        keep_act.setCheckable(True)
        keep_act.setChecked(self._config.floating_pet_keep_expanded)
        keep_act.triggered.connect(self._set_keep_expanded)
        menu.addAction(keep_act)

        op_menu = menu.addMenu("悬浮窗透明度")
        for label, ov in (("100%", 1.0), ("95% (推荐)", 0.95), ("80%", 0.80), ("60%", 0.60)):
            act = QAction(label, op_menu)
            act.setCheckable(True)
            act.setChecked(abs(self._config.floating_pet_opacity - ov) < 0.03)
            act.triggered.connect(lambda _chk, v=ov: self._set_opacity(v))
            op_menu.addAction(act)

        sc_menu = menu.addMenu("桌宠大小缩放")
        for label, sv in (("小巧 (85%)", 0.85), ("标准 (100%)", 1.0), ("较大 (120%)", 1.2), ("超大 (135%)", 1.35)):
            act = QAction(label, sc_menu)
            act.setCheckable(True)
            act.setChecked(abs(self._config.floating_pet_scale - sv) < 0.03)
            act.triggered.connect(lambda _chk, v=sv: self._set_scale(v))
            sc_menu.addAction(act)

        menu.addSeparator()

        close_act = QAction(render_ui_icon("close", 14, ic), "关闭桌宠", menu)
        close_act.triggered.connect(self.close_requested.emit)
        menu.addAction(close_act)

        menu.exec(self.mapToGlobal(pos))

    def _request_pet_enabled(self, _checked: bool = False) -> None:
        config = clone_config(self._config)
        config.floating_pet_enabled = True
        self.config_changed.emit(config)
