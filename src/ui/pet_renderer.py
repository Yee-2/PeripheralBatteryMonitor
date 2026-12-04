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
    QRadialGradient,
)

from src.models import BatteryStatus


class PetMood(str, Enum):
    HAPPY = "happy"
    CALM = "calm"
    LOW_BATTERY = "low_battery"
    CHARGING = "charging"
    SLEEPING = "sleeping"
    DRAGGING = "dragging"
    BOUNCING = "bouncing"


@dataclass(slots=True)
class PetRenderState:
    mood: PetMood
    lowest_percent: Optional[int]
    charging_count: int
    online_count: int
    phase: float = 0.0
    blink_factor: float = 0.0  # 0=open, 1=closed
    hovered: bool = False
    is_dark_theme: bool = True
    accent_color: QColor = field(default_factory=lambda: QColor("#10B981"))
    summary_text: str = "--"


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


def draw_cyber_pet(p: QPainter, rect: QRectF, state: PetRenderState) -> None:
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
    alpha_core = 95 if (state.hovered or state.mood == PetMood.CHARGING) else 60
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
        p.setBrush(QBrush(QColor(accent.red(), accent.green(), accent.blue(), 190)))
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
        QColor("#FB7185") if state.mood == PetMood.LOW_BATTERY else QColor("#38BDF8")
    )
    if state.mood == PetMood.HAPPY or state.mood == PetMood.BOUNCING:
        eye_col = QColor("#34D399")

    p.setPen(QPen(eye_col, max(2.0, w * 0.028), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)

    if state.mood == PetMood.SLEEPING or state.blink_factor > 0.7:
        # Closed gentle curved eyes
        for sx in (-1.0, 1.0):
            ex = cx + sx * eye_dx
            p.drawArc(
                QRectF(ex - visor_w * 0.10, eye_y - visor_h * 0.05, visor_w * 0.20, visor_h * 0.16),
                200 * 16,
                140 * 16,
            )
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
