"""Vector QPainter icons, high-DPI UI glyphs, dynamic tray battery icon, and multi-size .ico builder."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

from PIL import Image
from PyQt6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap

from src.models import BatteryStatus, ConnectionType, DeviceCategory


def battery_color(percent: Optional[int], status: BatteryStatus) -> QColor:
    if status == BatteryStatus.WIRED_POWER or percent is None:
        return QColor("#38BDF8")
    if status == BatteryStatus.SLEEPING:
        return QColor("#94A3B8")
    if status == BatteryStatus.FULL:
        return QColor("#10B981")
    if percent <= 15:
        return QColor("#EF4444")
    if percent <= 35:
        return QColor("#F59E0B")
    return QColor("#10B981")


def connection_color(conn: ConnectionType) -> QColor:
    return {
        ConnectionType.BLUETOOTH: QColor("#3B82F6"),
        ConnectionType.WIRELESS_24G: QColor("#8B5CF6"),
        ConnectionType.WIRED: QColor("#0EA5E9"),
    }.get(conn, QColor("#64748B"))


_UI_ICON_CACHE: dict[tuple[str, int, str, float], QPixmap] = {}


def render_ui_pixmap(
    name: str,
    size: int = 16,
    color: str | QColor = "#E2E8F0",
    dpr: float = 2.0,
) -> QPixmap:
    """Render a crisp high-DPI vector UI icon using QPainter paths."""
    qcol = QColor(color)
    scale = max(1.0, float(dpr))
    cache_key = (name, int(size), qcol.name(QColor.NameFormat.HexArgb), scale)
    cached = _UI_ICON_CACHE.get(cache_key)
    if cached is not None and not cached.isNull():
        return cached

    px = max(1, int(round(size * scale)))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(scale)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    s = float(size)
    stroke_w = max(1.4, s * 0.105)
    pen = QPen(
        qcol,
        stroke_w,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    def _pt(nx: float, ny: float) -> QPointF:
        return QPointF(s * nx, s * ny)

    if name == "refresh":
        arc = QRectF(s * 0.17, s * 0.17, s * 0.66, s * 0.66)
        p.drawArc(arc, 40 * 16, 285 * 16)
        arrow = QPainterPath()
        arrow.moveTo(_pt(0.79, 0.19))
        arrow.lineTo(_pt(0.83, 0.40))
        arrow.lineTo(_pt(0.62, 0.37))
        p.drawPath(arrow)

    elif name == "settings":
        p.drawEllipse(_pt(0.50, 0.50), s * 0.15, s * 0.15)
        p.drawEllipse(_pt(0.50, 0.50), s * 0.28, s * 0.28)
        for i in range(8):
            ang = math.radians(i * 45.0)
            p.drawLine(
                QPointF(s * 0.50 + math.cos(ang) * s * 0.28, s * 0.50 + math.sin(ang) * s * 0.28),
                QPointF(s * 0.50 + math.cos(ang) * s * 0.39, s * 0.50 + math.sin(ang) * s * 0.39),
            )

    elif name == "tray_hide":
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.20, s * 0.68, s * 0.60), s * 0.12, s * 0.12)
        p.drawLine(_pt(0.18, 0.64), _pt(0.82, 0.64))
        p.drawLine(_pt(0.50, 0.30), _pt(0.50, 0.54))
        p.drawLine(_pt(0.39, 0.44), _pt(0.50, 0.55))
        p.drawLine(_pt(0.61, 0.44), _pt(0.50, 0.55))

    elif name in ("pin", "pin_filled"):
        p.save()
        p.translate(s * 0.50, s * 0.50)
        p.rotate(35)
        head = QPainterPath()
        head.moveTo(-s * 0.16, -s * 0.28)
        head.lineTo(s * 0.16, -s * 0.28)
        head.lineTo(s * 0.11, -s * 0.04)
        head.lineTo(s * 0.22, s * 0.08)
        head.lineTo(-s * 0.22, s * 0.08)
        head.lineTo(-s * 0.11, -s * 0.04)
        head.closeSubpath()
        if name == "pin_filled":
            p.setBrush(QBrush(qcol))
        p.drawPath(head)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(0, s * 0.08), QPointF(0, s * 0.34))
        p.restore()

    elif name == "rename":
        path = QPainterPath()
        path.moveTo(_pt(0.20, 0.80))
        path.lineTo(_pt(0.25, 0.61))
        path.lineTo(_pt(0.67, 0.19))
        path.lineTo(_pt(0.81, 0.33))
        path.lineTo(_pt(0.39, 0.75))
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(_pt(0.59, 0.27), _pt(0.73, 0.41))

    elif name == "image":
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.18, s * 0.72, s * 0.64), s * 0.12, s * 0.12)
        p.setBrush(QBrush(qcol))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(_pt(0.34, 0.37), s * 0.065, s * 0.065)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        mt = QPainterPath()
        mt.moveTo(_pt(0.22, 0.72))
        mt.lineTo(_pt(0.43, 0.50))
        mt.lineTo(_pt(0.57, 0.63))
        mt.lineTo(_pt(0.68, 0.52))
        mt.lineTo(_pt(0.80, 0.72))
        p.drawPath(mt)

    elif name == "pet":
        # Cute cyber cat/bot silhouette
        head = QPainterPath()
        head.moveTo(_pt(0.22, 0.40))
        head.lineTo(_pt(0.25, 0.16))
        head.lineTo(_pt(0.41, 0.30))
        head.lineTo(_pt(0.59, 0.30))
        head.lineTo(_pt(0.75, 0.16))
        head.lineTo(_pt(0.78, 0.40))
        head.quadTo(_pt(0.84, 0.76), _pt(0.50, 0.82))
        head.quadTo(_pt(0.16, 0.76), _pt(0.22, 0.40))
        p.drawPath(head)
        p.setBrush(QBrush(qcol))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(_pt(0.39, 0.52), s * 0.055, s * 0.055)
        p.drawEllipse(_pt(0.61, 0.52), s * 0.055, s * 0.055)

    elif name == "theme_dark":
        # Crescent moon
        moon = QPainterPath()
        moon.addEllipse(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64))
        cut = QPainterPath()
        cut.addEllipse(QRectF(s * 0.38, s * 0.12, s * 0.56, s * 0.56))
        p.setBrush(QBrush(qcol))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(moon.subtracted(cut))

    elif name == "theme_light":
        # Sun
        p.setBrush(QBrush(qcol))
        p.drawEllipse(_pt(0.50, 0.50), s * 0.17, s * 0.17)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(8):
            ang = math.radians(i * 45.0)
            p.drawLine(
                QPointF(s * 0.50 + math.cos(ang) * s * 0.27, s * 0.50 + math.sin(ang) * s * 0.27),
                QPointF(s * 0.50 + math.cos(ang) * s * 0.38, s * 0.50 + math.sin(ang) * s * 0.38),
            )

    elif name == "save":
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68), s * 0.10, s * 0.10)
        p.drawLine(_pt(0.30, 0.52), _pt(0.45, 0.67))
        p.drawLine(_pt(0.45, 0.67), _pt(0.72, 0.36))

    elif name == "undo":
        arc = QRectF(s * 0.22, s * 0.26, s * 0.58, s * 0.52)
        p.drawArc(arc, -45 * 16, 200 * 16)
        p.drawLine(_pt(0.24, 0.48), _pt(0.24, 0.27))
        p.drawLine(_pt(0.24, 0.48), _pt(0.44, 0.48))

    elif name == "bolt":
        bolt = QPainterPath()
        bolt.moveTo(_pt(0.56, 0.12))
        bolt.lineTo(_pt(0.26, 0.54))
        bolt.lineTo(_pt(0.48, 0.54))
        bolt.lineTo(_pt(0.42, 0.88))
        bolt.lineTo(_pt(0.74, 0.44))
        bolt.lineTo(_pt(0.52, 0.44))
        bolt.closeSubpath()
        p.setBrush(QBrush(qcol))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(bolt)

    elif name == "sleep":
        # Stylized Z + moon dot
        p.drawLine(_pt(0.22, 0.32), _pt(0.50, 0.32))
        p.drawLine(_pt(0.50, 0.32), _pt(0.22, 0.64))
        p.drawLine(_pt(0.22, 0.64), _pt(0.50, 0.64))
        p.drawLine(_pt(0.56, 0.46), _pt(0.78, 0.46))
        p.drawLine(_pt(0.78, 0.46), _pt(0.56, 0.72))
        p.drawLine(_pt(0.56, 0.72), _pt(0.78, 0.72))

    elif name == "warning":
        tri = QPainterPath()
        tri.moveTo(_pt(0.50, 0.16))
        tri.lineTo(_pt(0.86, 0.82))
        tri.lineTo(_pt(0.14, 0.82))
        tri.closeSubpath()
        p.drawPath(tri)
        p.drawLine(_pt(0.50, 0.40), _pt(0.50, 0.59))
        p.setBrush(QBrush(qcol))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(_pt(0.50, 0.71), s * 0.045, s * 0.045)

    elif name == "bluetooth":
        bt = QPainterPath()
        bt.moveTo(_pt(0.34, 0.34))
        bt.lineTo(_pt(0.68, 0.66))
        bt.lineTo(_pt(0.50, 0.84))
        bt.lineTo(_pt(0.50, 0.16))
        bt.lineTo(_pt(0.68, 0.34))
        bt.lineTo(_pt(0.34, 0.66))
        p.drawPath(bt)

    elif name == "wireless_24g":
        p.drawArc(QRectF(s * 0.16, s * 0.18, s * 0.68, s * 0.68), 35 * 16, 110 * 16)
        p.drawArc(QRectF(s * 0.30, s * 0.32, s * 0.40, s * 0.40), 35 * 16, 110 * 16)
        p.setBrush(QBrush(qcol))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(_pt(0.50, 0.69), s * 0.07, s * 0.07)

    elif name == "wired":
        p.drawRoundedRect(QRectF(s * 0.32, s * 0.16, s * 0.36, s * 0.28), s * 0.05, s * 0.05)
        p.drawLine(_pt(0.42, 0.16), _pt(0.42, 0.09))
        p.drawLine(_pt(0.58, 0.16), _pt(0.58, 0.09))
        p.drawLine(_pt(0.50, 0.44), _pt(0.50, 0.86))
        p.drawLine(_pt(0.36, 0.62), _pt(0.64, 0.62))

    elif name == "mouse":
        p.drawRoundedRect(QRectF(s * 0.27, s * 0.14, s * 0.46, s * 0.72), s * 0.22, s * 0.22)
        p.drawLine(_pt(0.50, 0.14), _pt(0.50, 0.44))
        p.drawLine(_pt(0.28, 0.44), _pt(0.72, 0.44))

    elif name == "headset":
        p.drawArc(QRectF(s * 0.20, s * 0.18, s * 0.60, s * 0.56), 0 * 16, 180 * 16)
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.46, s * 0.16, s * 0.30), s * 0.06, s * 0.06)
        p.drawRoundedRect(QRectF(s * 0.70, s * 0.46, s * 0.16, s * 0.30), s * 0.06, s * 0.06)

    elif name == "keyboard":
        p.drawRoundedRect(QRectF(s * 0.10, s * 0.26, s * 0.80, s * 0.48), s * 0.09, s * 0.09)
        p.setBrush(QBrush(qcol))
        p.setPen(Qt.PenStyle.NoPen)
        for col in range(4):
            p.drawRoundedRect(QRectF(s * (0.20 + col * 0.16), s * 0.37, s * 0.10, s * 0.08), s * 0.02, s * 0.02)
        p.drawRoundedRect(QRectF(s * 0.26, s * 0.54, s * 0.48, s * 0.08), s * 0.02, s * 0.02)

    elif name == "all_devices":
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.16, s * 0.28, s * 0.28), s * 0.06, s * 0.06)
        p.drawRoundedRect(QRectF(s * 0.56, s * 0.16, s * 0.28, s * 0.28), s * 0.06, s * 0.06)
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.56, s * 0.28, s * 0.28), s * 0.06, s * 0.06)
        p.drawRoundedRect(QRectF(s * 0.56, s * 0.56, s * 0.28, s * 0.28), s * 0.06, s * 0.06)

    elif name == "open_window":
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.24, s * 0.60, s * 0.60), s * 0.10, s * 0.10)
        p.drawLine(_pt(0.52, 0.48), _pt(0.84, 0.16))
        p.drawLine(_pt(0.62, 0.16), _pt(0.84, 0.16))
        p.drawLine(_pt(0.84, 0.16), _pt(0.84, 0.38))

    elif name == "close":
        p.drawLine(_pt(0.24, 0.24), _pt(0.76, 0.76))
        p.drawLine(_pt(0.76, 0.24), _pt(0.24, 0.76))

    elif name in ("lock", "unlock"):
        p.drawRoundedRect(QRectF(s * 0.22, s * 0.44, s * 0.56, s * 0.40), s * 0.09, s * 0.09)
        shackle = QRectF(s * 0.32, s * 0.18, s * 0.36, s * 0.34)
        if name == "lock":
            p.drawArc(shackle, 0 * 16, 180 * 16)
            p.drawLine(_pt(0.32, 0.35), _pt(0.32, 0.44))
            p.drawLine(_pt(0.68, 0.35), _pt(0.68, 0.44))
        else:
            p.drawArc(shackle, 20 * 16, 160 * 16)
            p.drawLine(_pt(0.32, 0.35), _pt(0.32, 0.44))

    elif name == "dock_edge":
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.18, s * 0.72, s * 0.64), s * 0.10, s * 0.10)
        p.setBrush(QBrush(qcol))
        p.drawRoundedRect(QRectF(s * 0.62, s * 0.26, s * 0.16, s * 0.48), s * 0.05, s * 0.05)

    p.end()
    _UI_ICON_CACHE[cache_key] = pm
    return pm


def render_ui_icon(
    name: str,
    size: int = 16,
    color: str | QColor = "#E2E8F0",
    dpr: float = 2.0,
) -> QIcon:
    return QIcon(render_ui_pixmap(name, size=size, color=color, dpr=dpr))


def draw_category_pixmap(
    category: DeviceCategory, size: int = 36, color: Optional[QColor] = None
) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    fg = color or QColor("#E2E8F0")
    pen = QPen(fg, max(1.6, size * 0.065), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    s = float(size)
    if category == DeviceCategory.MOUSE:
        body = QRectF(s * 0.27, s * 0.14, s * 0.46, s * 0.72)
        p.drawRoundedRect(body, s * 0.22, s * 0.22)
        p.drawLine(QPointF(s * 0.50, s * 0.14), QPointF(s * 0.50, s * 0.44))
        p.drawLine(QPointF(s * 0.27, s * 0.44), QPointF(s * 0.73, s * 0.44))
        wheel = QRectF(s * 0.46, s * 0.24, s * 0.08, s * 0.13)
        p.setBrush(QBrush(fg))
        p.drawRoundedRect(wheel, s * 0.04, s * 0.04)

    elif category == DeviceCategory.HEADSET:
        arc_rect = QRectF(s * 0.20, s * 0.18, s * 0.60, s * 0.60)
        p.drawArc(arc_rect, 0 * 16, 180 * 16)
        p.setBrush(QBrush(fg))
        left_cup = QRectF(s * 0.14, s * 0.46, s * 0.15, s * 0.30)
        right_cup = QRectF(s * 0.71, s * 0.46, s * 0.15, s * 0.30)
        p.drawRoundedRect(left_cup, s * 0.06, s * 0.06)
        p.drawRoundedRect(right_cup, s * 0.06, s * 0.06)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(s * 0.22, s * 0.76), QPointF(s * 0.42, s * 0.86))

    elif category == DeviceCategory.KEYBOARD:
        board = QRectF(s * 0.10, s * 0.26, s * 0.80, s * 0.48)
        p.drawRoundedRect(board, s * 0.09, s * 0.09)
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        for row, y in enumerate((0.36, 0.48, 0.60)):
            if row < 2:
                for col in range(5):
                    x = 0.18 + col * 0.14
                    p.drawRoundedRect(QRectF(s * x, s * y, s * 0.09, s * 0.07), s * 0.02, s * 0.02)
            else:
                p.drawRoundedRect(QRectF(s * 0.18, s * y, s * 0.09, s * 0.07), s * 0.02, s * 0.02)
                p.drawRoundedRect(QRectF(s * 0.31, s * y, s * 0.38, s * 0.07), s * 0.02, s * 0.02)
                p.drawRoundedRect(QRectF(s * 0.73, s * y, s * 0.09, s * 0.07), s * 0.02, s * 0.02)

    else:
        bat = QRectF(s * 0.18, s * 0.30, s * 0.56, s * 0.40)
        p.drawRoundedRect(bat, s * 0.07, s * 0.07)
        p.setBrush(QBrush(fg))
        p.drawRoundedRect(QRectF(s * 0.74, s * 0.42, s * 0.08, s * 0.16), s * 0.02, s * 0.02)
        p.drawRoundedRect(QRectF(s * 0.25, s * 0.37, s * 0.32, s * 0.26), s * 0.03, s * 0.03)

    p.end()
    return pm


def create_tray_icon(
    percent: Optional[int],
    status: BatteryStatus = BatteryStatus.UNKNOWN,
) -> QIcon:
    """Create a crisp 64x64 dynamic system tray icon showing percentage & color bar."""
    size = 64
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    accent = battery_color(percent, status)

    bg_rect = QRectF(3, 3, size - 6, size - 6)
    p.setBrush(QBrush(QColor("#0F172A")))
    p.setPen(QPen(QColor("#334155"), 2.5))
    p.drawRoundedRect(bg_rect, 13, 13)

    track_rect = QRectF(10, 47, 44, 8)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor("#1E293B")))
    p.drawRoundedRect(track_rect, 4, 4)

    fill_ratio = 1.0 if percent is None else max(0.08, min(1.0, percent / 100.0))
    fill_rect = QRectF(10, 47, 44 * fill_ratio, 8)
    p.setBrush(QBrush(accent))
    p.drawRoundedRect(fill_rect, 4, 4)

    text = "--" if percent is None else ("100" if percent >= 100 else f"{percent}")
    font = QFont("Microsoft YaHei UI", 22 if len(text) <= 2 else 17, QFont.Weight.Bold)
    p.setFont(font)
    p.setPen(QColor("#F8FAFC"))
    text_rect = QRectF(4, 7, size - 8, 38)
    p.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, text)

    if status == BatteryStatus.CHARGING:
        bolt = QPainterPath()
        bolt.moveTo(52, 6)
        bolt.lineTo(44, 17)
        bolt.lineTo(50, 17)
        bolt.lineTo(46, 28)
        bolt.lineTo(57, 15)
        bolt.lineTo(51, 15)
        bolt.closeSubpath()
        p.setBrush(QBrush(QColor("#FACC15")))
        p.setPen(QPen(QColor("#0F172A"), 1.2))
        p.drawPath(bolt)

    p.end()
    return QIcon(pm)


def create_app_pixmap(size: int = 256) -> QPixmap:
    """Create the main application icon pixmap."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    s = float(size)
    bg = QRectF(s * 0.06, s * 0.06, s * 0.88, s * 0.88)
    p.setBrush(QBrush(QColor("#0F172A")))
    p.setPen(QPen(QColor("#38BDF8"), max(2.0, s * 0.035)))
    p.drawRoundedRect(bg, s * 0.22, s * 0.22)

    bat = QRectF(s * 0.21, s * 0.30, s * 0.52, s * 0.40)
    p.setBrush(QBrush(QColor("#1E293B")))
    p.setPen(QPen(QColor("#E2E8F0"), max(2.0, s * 0.035)))
    p.drawRoundedRect(bat, s * 0.07, s * 0.07)

    tip = QRectF(s * 0.74, s * 0.42, s * 0.07, s * 0.16)
    p.setBrush(QBrush(QColor("#E2E8F0")))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(tip, s * 0.025, s * 0.025)

    p.setBrush(QBrush(QColor("#10B981")))
    p.drawRoundedRect(QRectF(s * 0.26, s * 0.36, s * 0.19, s * 0.28), s * 0.03, s * 0.03)
    p.setBrush(QBrush(QColor("#38BDF8")))
    p.drawRoundedRect(QRectF(s * 0.48, s * 0.36, s * 0.19, s * 0.28), s * 0.03, s * 0.03)

    bolt = QPainterPath()
    bolt.moveTo(s * 0.54, s * 0.17)
    bolt.lineTo(s * 0.41, s * 0.49)
    bolt.lineTo(s * 0.51, s * 0.49)
    bolt.lineTo(s * 0.45, s * 0.82)
    bolt.lineTo(s * 0.63, s * 0.45)
    bolt.lineTo(s * 0.52, s * 0.45)
    bolt.closeSubpath()
    p.setBrush(QBrush(QColor("#FACC15")))
    p.setPen(QPen(QColor("#0F172A"), max(1.0, s * 0.02)))
    p.drawPath(bolt)

    p.end()
    return pm


def create_app_icon() -> QIcon:
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(create_app_pixmap(sz))
    return icon


def generate_app_ico(output_path: Path) -> Path:
    """Render a multi-resolution Windows .ico file using QPainter + Pillow."""
    from io import BytesIO

    pm = create_app_pixmap(256)
    qbuf = QBuffer()
    qbuf.open(QIODevice.OpenModeFlag.WriteOnly)
    pm.save(qbuf, "PNG")
    raw_png = bytes(qbuf.data())
    qbuf.close()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.open(BytesIO(raw_png)).convert("RGBA")
    img.save(
        output_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return output_path
