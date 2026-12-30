"""High-DPI vector Cyber-Cat Battery Pet renderer using QPainter."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)

from src.models import BatteryStatus, DeviceCategory
from src.ui.icons import _resolve_icon_asset, battery_color, draw_category_pixmap, render_ui_pixmap

_PORCELAIN_CAT_PIXMAP: Optional[QPixmap] = None


def _get_porcelain_cat_pixmap() -> Optional[QPixmap]:
    global _PORCELAIN_CAT_PIXMAP
    if _PORCELAIN_CAT_PIXMAP is not None and not _PORCELAIN_CAT_PIXMAP.isNull():
        return _PORCELAIN_CAT_PIXMAP
    asset = _resolve_icon_asset("assets/pet_cat_v32.png")
    if asset is not None:
        pm = QPixmap(str(asset))
        if not pm.isNull():
            _PORCELAIN_CAT_PIXMAP = pm
            return pm
    return None


class PetMood(str, Enum):
    HAPPY = "happy"
    CALM = "calm"
    LOW_BATTERY = "low_battery"
    CHARGING = "charging"
    OFFLINE = "offline"
    SLEEPING = "sleeping"
    DRAGGING = "dragging"
    BOUNCING = "bouncing"


@dataclass(slots=True)
class PetDeviceBadge:
    device_id: str
    name: str
    category: DeviceCategory
    percent: Optional[int]
    status: BatteryStatus
    is_online: bool = True


@dataclass(slots=True)
class PetRenderState:
    mood: PetMood
    lowest_percent: Optional[int]
    charging_count: int
    online_count: int
    phase: float = 0.0
    blink_factor: float = 0.0  # 0=open, 1=closed
    gaze_x: float = 0.0
    gaze_y: float = 0.0
    hovered: bool = False
    is_dark_theme: bool = True
    accent_color: QColor = field(default_factory=lambda: QColor("#10B981"))
    summary_text: str = "--"
    devices: list = field(default_factory=list)  # list[PetDeviceBadge]
    opacity: float = 0.95

    def __post_init__(self) -> None:
        self.gaze_x = _clamp_gaze(self.gaze_x)
        self.gaze_y = _clamp_gaze(self.gaze_y)


def _clamp_gaze(value: float) -> float:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(value):
        return 0.0
    return max(-1.0, min(1.0, value))


def _draw_lightning(p: QPainter, cx: float, cy: float, size: float, fill: QColor, stroke: QColor) -> None:
    s = size
    path = QPainterPath()
    path.moveTo(cx + s * 0.12, cy - s * 0.50)
    path.lineTo(cx - s * 0.32, cy + s * 0.06)
    path.lineTo(cx + s * 0.02, cy + s * 0.06)
    path.lineTo(cx - s * 0.12, cy + s * 0.50)
    path.lineTo(cx + s * 0.32, cy - s * 0.06)
    path.lineTo(cx - s * 0.02, cy - s * 0.06)
    path.closeSubpath()
    p.setBrush(QBrush(fill))
    p.setPen(QPen(stroke, max(1.0, s * 0.08)))
    p.drawPath(path)


PET_MAX_ROWS = 4


def pet_panel_height(width: float, n_devices: int) -> float:
    """Height of the multi-device battery panel below the cat for a given widget width."""
    unit = width / 120.0
    rows = max(1, min(PET_MAX_ROWS, n_devices))
    return unit * 12.0 + rows * unit * 20.0


def _badge_text(b: "PetDeviceBadge") -> str:
    if b.percent is None:
        return "休眠" if b.status == BatteryStatus.SLEEPING else "--"
    if b.status == BatteryStatus.CHARGING:
        return f"⚡{b.percent}%"
    return f"{b.percent}%"


def _badge_icon_color(b: "PetDeviceBadge", is_dark: bool) -> QColor:
    if b.status == BatteryStatus.CHARGING:
        return QColor("#FACC15")
    if b.percent is not None and b.percent <= 15:
        return QColor("#FB7185")
    return QColor("#F8FAFC") if is_dark else QColor("#1E293B")


def _draw_porcelain_cat_pet(p: QPainter, rect: QRectF, state: PetRenderState) -> bool:
    """Render the official v3.2.0 white porcelain cat PNG with live belly battery & face mood."""
    cat_pm = _get_porcelain_cat_pixmap()
    if cat_pm is None:
        return False

    p.save()
    p.setOpacity(max(0.35, min(1.0, float(state.opacity))))
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    # Fit square cat cleanly inside rect with gentle breathing/bounce offset
    side = min(rect.width(), rect.height())
    bob = math.sin(state.phase * 2.0) * (side * 0.018)
    if state.mood == PetMood.BOUNCING:
        bob -= abs(math.sin(state.phase * 6.0)) * (side * 0.045)
    elif state.mood == PetMood.DRAGGING:
        bob -= side * 0.025
    elif state.mood == PetMood.SLEEPING:
        bob = math.sin(state.phase) * (side * 0.008)
    elif state.hovered:
        bob -= side * 0.015

    draw_side = side * (1.03 if state.hovered else 1.0)
    cx = rect.center().x()
    cy = rect.center().y() + bob
    target = QRectF(cx - draw_side / 2.0, cy - draw_side / 2.0, draw_side, draw_side)

    # Soft subtle ground shadow
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(17, 21, 45, 38 if not state.is_dark_theme else 85)))
    p.drawEllipse(QRectF(cx - draw_side * 0.30, target.bottom() - draw_side * 0.08, draw_side * 0.60, draw_side * 0.07))

    # Draw crisp transparent porcelain cat artwork
    p.drawPixmap(target, cat_pm, QRectF(cat_pm.rect()))

    # Dynamic face visor mood overlays (normal/happy/charging keeps the gorgeous default porcelain smile!)
    visor_cx = target.left() + draw_side * 0.50 + state.gaze_x * draw_side * 0.02
    visor_cy = target.top() + draw_side * 0.44 + state.gaze_y * draw_side * 0.015
    if state.mood == PetMood.SLEEPING or state.blink_factor > 0.5:
        # Soft per-eye cover matching the deep navy visor tone (no harsh rectangle seam)
        p.setBrush(QBrush(QColor(30, 34, 72, 245)))
        p.setPen(Qt.PenStyle.NoPen)
        for side_x in (-1, 1):
            ex_c = target.left() + draw_side * (0.50 + side_x * 0.125)
            ey_c = target.top() + draw_side * 0.425
            p.drawEllipse(QRectF(ex_c - draw_side * 0.068, ey_c - draw_side * 0.068, draw_side * 0.136, draw_side * 0.136))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#C8AAFF"), max(1.8, draw_side * 0.022), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for side_x in (-1, 1):
            ex_c = target.left() + draw_side * (0.50 + side_x * 0.125)
            ey_c = target.top() + draw_side * 0.425
            eye_r = QRectF(
                ex_c - draw_side * 0.052,
                ey_c - draw_side * 0.030,
                draw_side * 0.104,
                draw_side * 0.062,
            )
            p.drawArc(eye_r, 195 * 16, 150 * 16)
        if state.mood == PetMood.SLEEPING:
            p.setPen(QColor("#7E84A8") if not state.is_dark_theme else QColor("#D5D8F7"))
            p.setFont(QFont("Microsoft YaHei UI", max(7, int(draw_side * 0.088)), QFont.Weight.Bold))
            p.drawText(QPointF(target.right() - draw_side * 0.21, target.top() + draw_side * 0.23), "Z")
    elif state.mood == PetMood.LOW_BATTERY:
        # Subtle worried slanted brows
        p.setPen(QPen(QColor("#FF776C"), max(1.8, draw_side * 0.020), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(
            QPointF(visor_cx - draw_side * 0.18, visor_cy - draw_side * 0.06),
            QPointF(visor_cx - draw_side * 0.08, visor_cy - draw_side * 0.095),
        )
        p.drawLine(
            QPointF(visor_cx + draw_side * 0.18, visor_cy - draw_side * 0.06),
            QPointF(visor_cx + draw_side * 0.08, visor_cy - draw_side * 0.095),
        )
    elif state.mood == PetMood.OFFLINE:
        p.setBrush(QBrush(QColor(30, 34, 72, 235)))
        p.setPen(Qt.PenStyle.NoPen)
        for side_x in (-1, 1):
            ex_c = target.left() + draw_side * (0.50 + side_x * 0.125)
            ey_c = target.top() + draw_side * 0.425
            p.drawEllipse(QRectF(ex_c - draw_side * 0.068, ey_c - draw_side * 0.068, draw_side * 0.136, draw_side * 0.136))
        p.setPen(QPen(QColor("#9EA5C4"), max(2.0, draw_side * 0.024), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for side_x in (-1, 1):
            ex_c = target.left() + draw_side * (0.50 + side_x * 0.125)
            ey_c = target.top() + draw_side * 0.425
            p.drawLine(QPointF(ex_c - draw_side * 0.042, ey_c), QPointF(ex_c + draw_side * 0.042, ey_c))
    elif state.mood == PetMood.CHARGING:
        _draw_lightning(p, target.right() - draw_side * 0.16, target.top() + draw_side * 0.22, draw_side * 0.15, QColor("#FFDA68"), QColor("#121934"))

    # Dynamic battery readout centered cleanly inside the paw-safe belly pill (x: 0.275..0.725, y: 0.655..0.835)
    belly = QRectF(
        target.left() + draw_side * 0.285,
        target.top() + draw_side * 0.665,
        draw_side * 0.430,
        draw_side * 0.165,
    )
    pct = state.lowest_percent
    if state.mood == PetMood.OFFLINE:
        accent = QColor("#CBD0E2")
        txt = "离线"
    elif state.mood == PetMood.SLEEPING and pct is None:
        accent = QColor("#94A3B8")
        txt = "休眠"
    elif state.mood == PetMood.CHARGING and pct is not None:
        accent = QColor("#FFDA68")
        txt = f"{pct}%"
    elif pct is not None and pct <= 20:
        accent = QColor("#FF776C")
        txt = f"{pct}%"
    elif pct is not None and pct <= 50:
        accent = QColor("#FFA838")
        txt = f"{pct}%"
    elif pct is not None:
        accent = QColor("#42F1BB")
        txt = f"{pct}%"
    else:
        accent = QColor("#D5D8F7")
        txt = state.summary_text if state.summary_text else "--"

    # Compute exact compact icon + text widths so nothing ever clips or overlaps
    b_h = belly.height() * 0.56
    b_w = b_h * 1.42
    cap_w = max(1.4, b_h * 0.16)
    gap = belly.width() * 0.08

    f_px = max(7, int(round(belly.height() * (0.44 if len(txt) >= 4 else 0.52))))
    p.setFont(QFont("Microsoft YaHei UI", f_px, QFont.Weight.Bold))
    fm = p.fontMetrics()
    text_w = float(fm.horizontalAdvance(txt))
    group_w = b_w + cap_w + gap + text_w
    start_x = belly.center().x() - group_w / 2.0

    by = belly.center().y() - b_h / 2.0
    bat_rect = QRectF(start_x, by, b_w, b_h)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(accent, max(1.1, draw_side * 0.011)))
    p.drawRoundedRect(bat_rect, b_h * 0.22, b_h * 0.22)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(accent))
    p.drawRoundedRect(QRectF(bat_rect.right() + 0.8, by + b_h * 0.28, cap_w, b_h * 0.44), 0.9, 0.9)

    if state.mood == PetMood.CHARGING:
        _draw_lightning(p, bat_rect.center().x(), bat_rect.center().y(), b_h * 0.72, accent, QColor("#121934"))
    elif pct is not None and state.mood != PetMood.OFFLINE:
        bars = 3 if pct >= 70 else (2 if pct >= 35 else 1)
        pad_b = max(1.3, b_h * 0.17)
        slot_w = (bat_rect.width() - pad_b * 2 - 2 * pad_b * 0.52) / 3.0
        for i in range(bars):
            rx = bat_rect.left() + pad_b + i * (slot_w + pad_b * 0.52)
            p.drawRoundedRect(QRectF(rx, bat_rect.top() + pad_b, max(1.2, slot_w), bat_rect.height() - 2 * pad_b), 0.8, 0.8)
    else:
        p.drawRoundedRect(QRectF(bat_rect.left() + b_w * 0.22, bat_rect.center().y() - 0.9, b_w * 0.56, 1.8), 0.9, 0.9)

    txt_rect = QRectF(bat_rect.right() + cap_w + gap, belly.top(), text_w + 4.0, belly.height())
    p.setPen(QColor("#F8FAFC") if state.mood != PetMood.LOW_BATTERY else QColor("#FFA49C"))
    p.drawText(txt_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), txt)

    p.restore()
    return True


def draw_cyber_pet(p: QPainter, rect: QRectF, state: PetRenderState) -> None:
    """Render the v3.2.0 white porcelain cat pet (falls back to vector cat if asset missing)."""
    if _draw_porcelain_cat_pet(p, rect, state):
        return
    p.save()
    p.setOpacity(max(0.35, min(1.0, float(state.opacity))))
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    w = rect.width()
    devices = list(state.devices or [])[:PET_MAX_ROWS]
    panel_h = pet_panel_height(w, len(devices))
    cat_h = max(20.0, rect.height() - panel_h)

    # Cat drawn in a virtual rect so its proportions never stretch when rows are added
    virt_h = cat_h / 0.80
    virt_w = min(w, virt_h * 0.84)
    virt = QRectF(rect.center().x() - virt_w / 2.0, rect.top(), virt_w, virt_h)
    _draw_cat_body(p, virt, state)

    unit = w / 120.0
    panel = QRectF(rect.left() + unit * 4, rect.top() + cat_h, w - unit * 8, panel_h - unit * 3)
    is_dark = state.is_dark_theme
    bg = QColor(15, 23, 42, 234) if is_dark else QColor(255, 255, 255, 244)
    # Refined subtle border reducing high-saturation green distraction
    bd = QColor(state.accent_color.red(), state.accent_color.green(), state.accent_color.blue(), 110 if is_dark else 95)
    p.setBrush(QBrush(bg))
    p.setPen(QPen(bd, max(1.0, unit * 1.0)))
    p.drawRoundedRect(panel, unit * 10, unit * 10)

    text_col = QColor("#F8FAFC") if is_dark else QColor("#0F172A")
    track_col = QColor("#1E293B") if is_dark else QColor("#E2E8F0")

    if not devices:
        p.setPen(text_col)
        p.setFont(QFont("Microsoft YaHei UI", max(7, int(unit * 8.5)), QFont.Weight.Bold))
        p.drawText(panel, Qt.AlignmentFlag.AlignCenter, state.summary_text)
        p.restore()
        return

    inner = panel.adjusted(unit * 6, unit * 5, -unit * 6, -unit * 5)
    row_h = inner.height() / len(devices)
    icon_sz = max(10, int(round(unit * 13)))
    font = QFont("Microsoft YaHei UI", max(6, int(round(unit * 7.2))), QFont.Weight.Bold)
    p.setFont(font)
    pct_w = unit * 34

    for i, b in enumerate(devices):
        ry = inner.top() + i * row_h
        cy = ry + row_h / 2.0
        icon = draw_category_pixmap(b.category, size=icon_sz, color=_badge_icon_color(b, is_dark))
        p.drawPixmap(int(inner.left()), int(cy - icon_sz / 2.0), icon)

        bar_l = inner.left() + icon_sz + unit * 5
        bar_r = inner.right() - pct_w - unit * 3
        bar_h = max(3.0, unit * 4.5)
        track = QRectF(bar_l, cy - bar_h / 2.0, max(4.0, bar_r - bar_l), bar_h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(track_col))
        p.drawRoundedRect(track, bar_h / 2.0, bar_h / 2.0)
        ratio = 0.0 if b.percent is None else max(0.06, min(1.0, b.percent / 100.0))
        if ratio > 0:
            p.setBrush(QBrush(battery_color(b.percent, b.status)))
            p.drawRoundedRect(QRectF(track.left(), track.top(), track.width() * ratio, bar_h), bar_h / 2.0, bar_h / 2.0)

        col = battery_color(b.percent, b.status) if (b.percent is not None and b.percent <= 35) else text_col
        p.setPen(col)
        p.drawText(
            QRectF(inner.right() - pct_w, ry, pct_w, row_h),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
            _badge_text(b),
        )

    p.restore()


def draw_vertical_sidebar_strip(
    p: QPainter,
    rect: QRectF,
    devices: list,
    *,
    dock_edge: str = "right",
    is_dark_theme: bool = True,
    opacity: float = 0.95,
    hovered_index: int = -1,
) -> list[QRectF]:
    """Render an edge-docked vertical battery strip: one slot per wireless device (icon + vertical bar + %)."""
    p.save()
    p.setOpacity(max(0.35, min(1.0, float(opacity))))
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    w = rect.width()
    unit = w / 38.0
    radius = unit * 12.0
    body = rect.adjusted(0.7, 0.7, -0.7, -0.7)

    # Capsule flat against the docked edge
    path = QPainterPath()
    if dock_edge == "left":
        path.moveTo(body.left(), body.top())
        path.lineTo(body.right() - radius, body.top())
        path.quadTo(body.right(), body.top(), body.right(), body.top() + radius)
        path.lineTo(body.right(), body.bottom() - radius)
        path.quadTo(body.right(), body.bottom(), body.right() - radius, body.bottom())
        path.lineTo(body.left(), body.bottom())
        path.closeSubpath()
    else:
        path.moveTo(body.right(), body.top())
        path.lineTo(body.left() + radius, body.top())
        path.quadTo(body.left(), body.top(), body.left(), body.top() + radius)
        path.lineTo(body.left(), body.bottom() - radius)
        path.quadTo(body.left(), body.bottom(), body.left() + radius, body.bottom())
        path.lineTo(body.right(), body.bottom())
        path.closeSubpath()

    bg = QColor(15, 23, 42, 236) if is_dark_theme else QColor(255, 255, 255, 244)
    border = QColor(56, 189, 248, 120) if is_dark_theme else QColor(2, 132, 199, 110)
    p.setBrush(QBrush(bg))
    p.setPen(QPen(border, 1.4))
    p.drawPath(path)

    # Glowing accent line on the edge side
    glow_x = body.left() + 1.5 if dock_edge == "left" else body.right() - 1.5
    p.setPen(QPen(QColor(56, 189, 248, 170), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(glow_x, body.top() + radius), QPointF(glow_x, body.bottom() - radius))

    text_col = QColor("#F8FAFC") if is_dark_theme else QColor("#0F172A")
    track_col = QColor("#1E293B") if is_dark_theme else QColor("#E2E8F0")
    divider = QColor(148, 163, 184, 51)

    slots = list(devices or [])
    pad = unit * 7.0
    inner = rect.adjusted(0, pad, 0, -pad)
    n = max(1, len(slots))
    slot_h = inner.height() / n
    icon_sz = max(10, int(round(unit * 14)))
    bar_w = max(7.0, w * 0.24)
    font = QFont("Microsoft YaHei UI", max(6, int(round(unit * 7.0))), QFont.Weight.Bold)
    cx = rect.center().x()
    hit_rects: list[QRectF] = []

    for i in range(n):
        sy = inner.top() + i * slot_h
        slot = QRectF(rect.left(), sy, w, slot_h)
        hit_rects.append(slot)
        if i == hovered_index and slots:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(56, 189, 248, 38)))
            p.drawRoundedRect(slot.adjusted(unit * 3, 1, -unit * 3, -1), unit * 7, unit * 7)
        if i > 0:
            p.setPen(QPen(divider, 1.0))
            p.drawLine(QPointF(rect.left() + unit * 7, sy), QPointF(rect.right() - unit * 7, sy))

        b = slots[i] if slots else None
        top = sy + unit * 5
        if b is not None:
            icon = draw_category_pixmap(b.category, size=icon_sz, color=_badge_icon_color(b, is_dark_theme))
        else:
            icon = render_ui_pixmap("all_devices", icon_sz, QColor("#94A3B8"))
        p.drawPixmap(int(cx - icon_sz / 2.0), int(top), icon)

        label_h = unit * 13
        bar_top = top + icon_sz + unit * 5
        bar_bottom = sy + slot_h - label_h - unit * 3
        bar_h = max(10.0, bar_bottom - bar_top)
        bar = QRectF(cx - bar_w / 2.0, bar_top, bar_w, bar_h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(track_col))
        p.drawRoundedRect(bar, bar_w / 2.0, bar_w / 2.0)

        pct = b.percent if b is not None else None
        if pct is not None:
            ratio = max(0.06, min(1.0, pct / 100.0))
            fill_h = max(bar_w, bar_h * ratio)
            p.setBrush(QBrush(battery_color(pct, b.status)))
            p.drawRoundedRect(QRectF(bar.left(), bar.bottom() - fill_h, bar_w, fill_h), bar_w / 2.0, bar_w / 2.0)
            if b.status == BatteryStatus.CHARGING:
                _draw_lightning(p, cx, bar.top() + bar_w * 1.1, bar_w * 1.5, QColor("#FACC15"), QColor("#0F172A"))

        p.setFont(font)
        if b is not None and pct is not None and pct <= 35:
            p.setPen(battery_color(pct, b.status))
        else:
            p.setPen(text_col)
        txt = "--" if pct is None else f"{pct}%"
        if b is not None and pct is None and b.status == BatteryStatus.SLEEPING:
            txt = "休眠"
        p.drawText(
            QRectF(rect.left(), bar.bottom() + unit * 2, w, label_h),
            Qt.AlignmentFlag.AlignCenter,
            txt,
        )

    p.restore()
    return hit_rects if slots else []


def _draw_cat_body(p: QPainter, rect: QRectF, state: PetRenderState) -> None:
    """Render an expressive, crisp vector cyber-cat battery companion inside `rect`."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    w = rect.width()
    h = rect.height()
    cx = rect.center().x()

    # Motion offsets
    bob = math.sin(state.phase * 2.0) * (h * 0.024)
    if state.mood == PetMood.BOUNCING:
        bob -= abs(math.sin(state.phase * 6.0)) * (h * 0.05)
    elif state.mood == PetMood.DRAGGING:
        bob -= h * 0.025
    elif state.mood == PetMood.SLEEPING:
        bob = math.sin(state.phase) * (h * 0.012)

    accent = state.accent_color
    body_w = w * 0.66
    body_h = h * 0.52
    body_x = cx - body_w / 2.0
    body_y = rect.top() + h * 0.19 + bob

    # 1. Ground shadow
    shadow_w = body_w * (0.68 if state.mood == PetMood.DRAGGING else 0.78)
    shadow_rect = QRectF(cx - shadow_w / 2.0, body_y + body_h - h * 0.01, shadow_w, h * 0.075)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(2, 6, 23, 85)))
    p.drawEllipse(shadow_rect)

    # 2. Soft energy aura halo behind character
    halo_r = body_w * 0.62
    halo_center = QPointF(cx, body_y + body_h * 0.52)
    halo = QRadialGradient(halo_center, halo_r)
    alpha_core = 64 if (state.hovered or state.mood == PetMood.CHARGING) else 38
    halo.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), alpha_core))
    halo.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
    p.setBrush(QBrush(halo))
    p.drawEllipse(halo_center, halo_r, halo_r)

    # 3. Energy tail (curling cute cyber tail on right)
    tail_wag = math.sin(state.phase * 3.0) * (h * 0.04)
    tail_path = QPainterPath()
    tx0 = body_x + body_w * 0.86
    ty0 = body_y + body_h * 0.72
    tail_path.moveTo(tx0, ty0)
    tail_path.cubicTo(
        tx0 + w * 0.15,
        ty0 - h * 0.04 + tail_wag,
        tx0 + w * 0.16,
        ty0 - h * 0.24 + tail_wag,
        tx0 + w * 0.07,
        ty0 - h * 0.26 + tail_wag,
    )
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#334155"), max(3.5, w * 0.055), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawPath(tail_path)
    p.setPen(QPen(accent, max(1.8, w * 0.025), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawPath(tail_path)

    # 4. Cute antenna on top of head
    ant_x = cx
    ant_top_y = body_y - h * 0.095
    p.setPen(QPen(QColor("#94A3B8"), max(1.6, w * 0.022), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(ant_x, body_y + h * 0.02), QPointF(ant_x, ant_top_y + h * 0.02))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(accent))
    p.drawEllipse(QPointF(ant_x, ant_top_y), w * 0.036, w * 0.036)

    # 5. Cat ears
    ear_fill = QLinearGradient(body_x, body_y - h * 0.08, body_x, body_y + body_h)
    ear_fill.setColorAt(0.0, QColor("#334155"))
    ear_fill.setColorAt(1.0, QColor("#1E293B"))
    p.setPen(QPen(QColor("#475569"), max(1.3, w * 0.016), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QBrush(ear_fill))

    for side in (-1.0, 1.0):
        ear = QPainterPath()
        ex_base = cx + side * body_w * 0.34
        ex_tip = cx + side * body_w * 0.43
        ex_in = cx + side * body_w * 0.13
        ear.moveTo(ex_base, body_y + body_h * 0.22)
        ear.lineTo(ex_tip, body_y - body_h * 0.14)
        ear.lineTo(ex_in, body_y + body_h * 0.07)
        ear.closeSubpath()
        p.drawPath(ear)

        # Glowing inner ear triangle
        inner = QPainterPath()
        inner.moveTo(cx + side * body_w * 0.31, body_y + body_h * 0.16)
        inner.lineTo(cx + side * body_w * 0.38, body_y - body_h * 0.05)
        inner.lineTo(cx + side * body_w * 0.19, body_y + body_h * 0.08)
        inner.closeSubpath()
        p.setBrush(QBrush(QColor(accent.red(), accent.green(), accent.blue(), 145)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(inner)
        p.setBrush(QBrush(ear_fill))
        p.setPen(QPen(QColor("#475569"), max(1.3, w * 0.016)))

    # 6. Main rounded cyber chassis
    body_rect = QRectF(body_x, body_y, body_w, body_h)
    shell_grad = QLinearGradient(body_rect.topLeft(), body_rect.bottomLeft())
    shell_grad.setColorAt(0.0, QColor("#334155"))
    shell_grad.setColorAt(0.55, QColor("#1E293B"))
    shell_grad.setColorAt(1.0, QColor("#0F172A"))
    p.setBrush(QBrush(shell_grad))
    p.setPen(QPen(accent.lighter(115) if state.hovered else QColor("#64748B"), max(1.6, w * 0.02)))
    p.drawRoundedRect(body_rect, body_w * 0.34, body_h * 0.36)

    # Little dangling paws when dragged
    if state.mood == PetMood.DRAGGING:
        p.setBrush(QBrush(QColor("#1E293B")))
        p.setPen(QPen(QColor("#64748B"), max(1.2, w * 0.015)))
        p.drawRoundedRect(QRectF(cx - body_w * 0.28, body_y + body_h * 0.88, body_w * 0.14, body_h * 0.17), 5, 5)
        p.drawRoundedRect(QRectF(cx + body_w * 0.14, body_y + body_h * 0.88, body_w * 0.14, body_h * 0.17), 5, 5)

    # 7. High-contrast OLED visor face screen
    visor_w = body_w * 0.78
    visor_h = body_h * 0.62
    visor_rect = QRectF(cx - visor_w / 2.0, body_y + body_h * 0.19, visor_w, visor_h)
    p.setBrush(QBrush(QColor("#070D19")))
    p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 120), max(1.2, w * 0.014)))
    p.drawRoundedRect(visor_rect, visor_h * 0.32, visor_h * 0.32)

    # 8. Expressive eyes & mouth inside visor
    eye_y = visor_rect.center().y() - visor_h * 0.05
    eye_dx = visor_w * 0.22
    eye_col = QColor("#FACC15") if state.mood == PetMood.CHARGING else (
        QColor("#FB7185") if state.mood == PetMood.LOW_BATTERY else (
            QColor("#94A3B8") if state.mood == PetMood.OFFLINE else QColor("#38BDF8")
        )
    )
    if state.mood == PetMood.HAPPY or state.mood == PetMood.BOUNCING:
        eye_col = QColor("#34D399")

    p.setPen(QPen(eye_col, max(2.0, w * 0.028), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)

    gaze_dx = state.gaze_x * visor_w * 0.035
    gaze_dy = state.gaze_y * visor_h * 0.035
    if state.mood == PetMood.SLEEPING or state.blink_factor > 0.7:
        # Closed gentle curved eyes
        for sx in (-1.0, 1.0):
            ex = cx + sx * eye_dx
            p.drawArc(
                QRectF(ex - visor_w * 0.10, eye_y - visor_h * 0.05, visor_w * 0.20, visor_h * 0.16),
                200 * 16,
                140 * 16,
            )
    elif state.mood == PetMood.OFFLINE:
        for sx in (-1.0, 1.0):
            ex = cx + sx * eye_dx
            p.drawArc(
                QRectF(ex - visor_w * 0.10, eye_y - visor_h * 0.02, visor_w * 0.20, visor_h * 0.14),
                200 * 16,
                140 * 16,
            )
    elif state.hovered:
        p.setPen(Qt.PenStyle.NoPen)
        for sx in (-1.0, 1.0):
            ex = cx + sx * eye_dx + gaze_dx
            ey = eye_y + gaze_dy
            p.setBrush(QBrush(eye_col))
            p.drawEllipse(QPointF(ex, ey), visor_w * 0.06, visor_h * 0.095)
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.drawEllipse(QPointF(ex - visor_w * 0.018, ey - visor_h * 0.035), visor_w * 0.019, visor_h * 0.025)
    elif state.mood in (PetMood.HAPPY, PetMood.CHARGING, PetMood.BOUNCING):
        # Cheerful happy ^ ^ arc eyes
        for sx in (-1.0, 1.0):
            ex = cx + sx * eye_dx
            p.drawArc(
                QRectF(ex - visor_w * 0.10, eye_y - visor_h * 0.09, visor_w * 0.20, visor_h * 0.20),
                20 * 16,
                140 * 16,
            )
    elif state.mood == PetMood.LOW_BATTERY:
        # Droopy worried eyes
        for sx in (-1.0, 1.0):
            ex = cx + sx * eye_dx
            p.setBrush(QBrush(eye_col))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(ex, eye_y + visor_h * 0.03), visor_w * 0.06, visor_h * 0.09)
            p.setPen(QPen(eye_col, max(1.8, w * 0.022), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(
                QPointF(ex - sx * visor_w * 0.09, eye_y - visor_h * 0.12),
                QPointF(ex + sx * visor_w * 0.08, eye_y - visor_h * 0.05),
            )
    elif state.mood == PetMood.DRAGGING:
        # Surprised O O eyes
        p.setBrush(Qt.BrushStyle.NoBrush)
        for sx in (-1.0, 1.0):
            ex = cx + sx * eye_dx
            p.drawEllipse(QPointF(ex, eye_y), visor_w * 0.075, visor_h * 0.12)
    else:
        # Calm glowing pill eyes
        p.setBrush(QBrush(eye_col))
        p.setPen(Qt.PenStyle.NoPen)
        for sx in (-1.0, 1.0):
            ex = cx + sx * eye_dx
            p.drawRoundedRect(
                QRectF(ex - visor_w * 0.055, eye_y - visor_h * 0.11, visor_w * 0.11, visor_h * 0.22),
                visor_w * 0.05,
                visor_w * 0.05,
            )
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.drawEllipse(QPointF(ex - visor_w * 0.015, eye_y - visor_h * 0.05), visor_w * 0.022, visor_w * 0.022)
            p.setBrush(QBrush(eye_col))

    # Blush cheeks
    p.setPen(Qt.PenStyle.NoPen)
    blush_col = QColor(244, 114, 182, 95) if state.mood != PetMood.LOW_BATTERY else QColor(239, 68, 68, 85)
    p.setBrush(QBrush(blush_col))
    p.drawEllipse(QPointF(cx - visor_w * 0.32, eye_y + visor_h * 0.15), visor_w * 0.065, visor_h * 0.055)
    p.drawEllipse(QPointF(cx + visor_w * 0.32, eye_y + visor_h * 0.15), visor_w * 0.065, visor_h * 0.055)

    # Cute cat mouth
    mouth_y = eye_y + visor_h * 0.18
    p.setPen(QPen(QColor("#E2E8F0"), max(1.4, w * 0.018), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if state.mood == PetMood.LOW_BATTERY:
        p.drawArc(QRectF(cx - visor_w * 0.07, mouth_y, visor_w * 0.14, visor_h * 0.10), 20 * 16, 140 * 16)
    elif state.mood == PetMood.OFFLINE:
        p.drawLine(QPointF(cx - visor_w * 0.06, mouth_y), QPointF(cx + visor_w * 0.06, mouth_y))
    elif state.mood != PetMood.DRAGGING:
        p.drawArc(QRectF(cx - visor_w * 0.08, mouth_y - visor_h * 0.05, visor_w * 0.08, visor_h * 0.09), 190 * 16, 160 * 16)
        p.drawArc(QRectF(cx, mouth_y - visor_h * 0.05, visor_w * 0.08, visor_h * 0.09), 190 * 16, 160 * 16)

    # 9. Floating status effects (charging lightning / low battery alert / Zzz)
    if state.mood == PetMood.CHARGING:
        orbit_x = cx + body_w * 0.46 * math.cos(state.phase * 1.8)
        orbit_y = body_y + body_h * 0.18 + math.sin(state.phase * 2.5) * h * 0.04
        _draw_lightning(p, orbit_x, orbit_y, w * 0.13, QColor("#FACC15"), QColor("#0F172A"))
    elif state.mood == PetMood.LOW_BATTERY:
        pulse = 0.85 + 0.15 * math.sin(state.phase * 4.0)
        bx = cx + body_w * 0.36
        by = body_y - h * 0.02
        br = w * 0.09 * pulse
        p.setBrush(QBrush(QColor("#EF4444")))
        p.setPen(QPen(QColor("#FFFFFF"), 1.3))
        p.drawEllipse(QPointF(bx, by), br, br)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(QFont("Microsoft YaHei UI", max(7, int(w * 0.095)), QFont.Weight.Bold))
        p.drawText(QRectF(bx - br, by - br, br * 2, br * 2), Qt.AlignmentFlag.AlignCenter, "!")
    elif state.mood == PetMood.SLEEPING:
        drift = (state.phase % math.tau) / math.tau
        zx = cx + body_w * 0.34 + drift * w * 0.08
        zy = body_y + h * 0.04 - drift * h * 0.11
        alpha_z = max(40, int(230 * (1.0 - drift * 0.7)))
        p.setPen(QColor(148, 163, 184, alpha_z))
        p.setFont(QFont("Segoe UI", max(7, int(w * 0.095)), QFont.Weight.Bold))
        p.drawText(QPointF(zx, zy), "Zzz")

    # 10. Compact bottom battery summary pill
    pill_w = w * 0.78
    pill_h = h * 0.205
    pill_x = cx - pill_w / 2.0
    pill_y = rect.bottom() - pill_h - h * 0.03
    pill_rect = QRectF(pill_x, pill_y, pill_w, pill_h)

    pill_bg = QColor(15, 23, 42, 230) if state.is_dark_theme else QColor(255, 255, 255, 240)
    pill_border = QColor(accent.red(), accent.green(), accent.blue(), 190)
    p.setBrush(QBrush(pill_bg))
    p.setPen(QPen(pill_border, max(1.2, w * 0.015)))
    p.drawRoundedRect(pill_rect, pill_h / 2.0, pill_h / 2.0)

    # Mini bar inside pill bottom
    bar_pad = pill_w * 0.12
    bar_h = max(2.5, pill_h * 0.17)
    bar_track = QRectF(pill_x + bar_pad, pill_rect.bottom() - bar_h - 3.0, pill_w - 2 * bar_pad, bar_h)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor("#1E293B") if state.is_dark_theme else QColor("#E2E8F0")))
    p.drawRoundedRect(bar_track, bar_h / 2.0, bar_h / 2.0)

    pct_ratio = 1.0 if state.lowest_percent is None else max(0.06, min(1.0, state.lowest_percent / 100.0))
    bar_fill = QRectF(bar_track.left(), bar_track.top(), bar_track.width() * pct_ratio, bar_h)
    p.setBrush(QBrush(accent))
    p.drawRoundedRect(bar_fill, bar_h / 2.0, bar_h / 2.0)

    # Text inside pill
    text_col = QColor("#F8FAFC") if state.is_dark_theme else QColor("#0F172A")
    p.setPen(text_col)
    p.setFont(QFont("Microsoft YaHei UI", max(7, int(pill_h * 0.43)), QFont.Weight.Bold))
    text_rect = QRectF(pill_x + 4, pill_y + 1, pill_w - 8, pill_h - bar_h - 3)
    p.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, state.summary_text)

    p.end()
