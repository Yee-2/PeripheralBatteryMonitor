"""Lightweight high-DPI QPainter battery history trend chart (24h / 7d) with hover tooltip."""

from __future__ import annotations

from datetime import datetime
from typing import Optional, Sequence

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PyQt6.QtWidgets import QWidget

from src.core.history import BatterySample
from src.models import BatteryStatus
from src.ui.theme import get_palette


class BatteryHistoryChart(QWidget):
    """Smooth area/line chart rendering battery percentage history with charging highlights."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._samples: list[BatterySample] = []
        self._window_hours: int = 24
        self._theme: str = "dark"
        self._hover_idx: Optional[int] = None
        self._points: list[tuple[QPointF, BatterySample]] = []
        self.setMinimumHeight(185)
        self.setMouseTracking(True)

    def set_theme(self, theme: str) -> None:
        if self._theme != theme:
            self._theme = theme
            self.update()

    def set_data(self, samples: Sequence[BatterySample], window_hours: int = 24) -> None:
        self._samples = [s for s in samples if s.battery_percent is not None]
        self._window_hours = max(1, int(window_hours))
        self._hover_idx = None
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self._points:
            self._hover_idx = None
            return
        mx = event.position().x()
        best_idx = min(
            range(len(self._points)),
            key=lambda i: abs(self._points[i][0].x() - mx),
        )
        if best_idx != self._hover_idx:
            self._hover_idx = best_idx
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        if self._hover_idx is not None:
            self._hover_idx = None
            self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        pal = get_palette(self._theme)
        is_dark = self._theme != "light"
        w = float(self.width())
        h = float(self.height())
        card_rect = QRectF(0.5, 0.5, max(1.0, w - 1.0), max(1.0, h - 1.0))

        p.setBrush(QBrush(QColor(pal["input"])))
        p.setPen(QPen(QColor(pal["border"]), 1.0))
        p.drawRoundedRect(card_rect, 11.0, 11.0)

        pad_l, pad_r, pad_t, pad_b = 46.0, 20.0, 24.0, 32.0
        plot = QRectF(pad_l, pad_t, max(10.0, w - pad_l - pad_r), max(10.0, h - pad_t - pad_b))

        # Horizontal grid lines (0%, 25%, 50%, 75%, 100%)
        grid_col = QColor(pal["border"])
        grid_col.setAlpha(150 if is_dark else 200)
        lbl_col = QColor(pal["text_muted"])
        p.setFont(QFont("Microsoft YaHei UI", 9))

        for pct in (0, 25, 50, 75, 100):
            y = plot.bottom() - (pct / 100.0) * plot.height()
            pen = QPen(grid_col, 1.0, Qt.PenStyle.DashLine if pct not in (0, 100) else Qt.PenStyle.SolidLine)
            p.setPen(pen)
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(lbl_col)
            p.drawText(
                QRectF(4.0, y - 9.0, pad_l - 10.0, 18.0),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{pct}%",
            )

        if len(self._samples) < 2:
            self._points = []
            p.setPen(lbl_col)
            p.setFont(QFont("Microsoft YaHei UI", 10, QFont.Weight.DemiBold))
            msg = "暂无历史记录 · 持续监测后自动生成电量曲线（数据积累中）"
            if len(self._samples) == 1:
                s0 = self._samples[0]
                t_str = datetime.fromtimestamp(s0.ts).strftime("%H:%M")
                msg = f"已记录 1 条（{t_str} · {s0.battery_percent}%）· 覆盖 < 1 分钟 · 数据积累中"
            p.drawText(plot, Qt.AlignmentFlag.AlignCenter, msg)
            p.end()
            return

        t_min = self._samples[0].ts
        t_max = self._samples[-1].ts
        span = max(1.0, t_max - t_min)

        self._points = []
        for s in self._samples:
            pct = float(s.battery_percent or 0)
            x = plot.left() + ((s.ts - t_min) / span) * plot.width()
            y = plot.bottom() - (max(0.0, min(100.0, pct)) / 100.0) * plot.height()
            self._points.append((QPointF(x, y), s))

        # Subtle area fill under curve
        area_path = QPainterPath()
        first_pt = self._points[0][0]
        area_path.moveTo(QPointF(first_pt.x(), plot.bottom()))
        area_path.lineTo(first_pt)
        for pt, _s in self._points[1:]:
            area_path.lineTo(pt)
        last_pt = self._points[-1][0]
        area_path.lineTo(QPointF(last_pt.x(), plot.bottom()))
        area_path.closeSubpath()

        accent = QColor(pal["accent"])
        grad = QLinearGradient(0, plot.top(), 0, plot.bottom())
        g_top = QColor(accent)
        g_top.setAlpha(72 if is_dark else 58)
        g_bot = QColor(accent)
        g_bot.setAlpha(4)
        grad.setColorAt(0.0, g_top)
        grad.setColorAt(1.0, g_bot)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad))
        p.drawPath(area_path)

        # Styled segment strokes distinguishing charging, discharging, and sleeping/offline
        chg_col = QColor(pal["warning"])
        sleep_col = QColor(pal["text_muted"])
        for (p1, s1), (p2, s2) in zip(self._points, self._points[1:]):
            if (not s1.is_online) or (not s2.is_online) or s1.status == BatteryStatus.SLEEPING.value or s2.status == BatteryStatus.SLEEPING.value:
                seg_pen = QPen(sleep_col, 1.8, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap)
            elif s1.status == BatteryStatus.CHARGING.value or s2.status == BatteryStatus.CHARGING.value:
                seg_pen = QPen(chg_col, 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            else:
                seg_pen = QPen(accent, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            p.setPen(seg_pen)
            p.drawLine(p1, p2)

        # Highlight charging & sleeping/offline sample markers
        for pt, s in self._points:
            if s.status == BatteryStatus.CHARGING.value:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(chg_col))
                p.drawEllipse(pt, 3.2, 3.2)
            elif (not s.is_online) or s.status == BatteryStatus.SLEEPING.value:
                p.setBrush(QBrush(QColor(pal["input"])))
                p.setPen(QPen(sleep_col, 1.4))
                p.drawEllipse(pt, 2.8, 2.8)

        # Clear 4-tick time axis labels for both 24h and 7d views
        fmt = "%H:%M" if self._window_hours <= 24 else "%m-%d"
        tick_count = 4
        p.setPen(lbl_col)
        p.setFont(QFont("Microsoft YaHei UI", 9))
        for i in range(tick_count):
            frac = i / float(tick_count - 1)
            t_val = t_min + frac * (t_max - t_min)
            tx = plot.left() + frac * plot.width()
            align = (
                Qt.AlignmentFlag.AlignLeft
                if i == 0
                else (Qt.AlignmentFlag.AlignRight if i == tick_count - 1 else Qt.AlignmentFlag.AlignHCenter)
            )
            box_x = tx if i == 0 else (tx - 66.0 if i == tick_count - 1 else tx - 33.0)
            p.drawText(
                QRectF(box_x, plot.bottom() + 7.0, 66.0, 18.0),
                align | Qt.AlignmentFlag.AlignVCenter,
                datetime.fromtimestamp(t_val).strftime(fmt),
            )

        # Small corner badge indicating actual recorded duration when sparse (< 30 min)
        if span < 1800.0:
            mins = max(1, int(round(span / 60.0)))
            note = f"当前仅记录 {len(self._samples)} 条（覆盖约 {mins} 分钟）· 数据积累中"
            p.setPen(lbl_col)
            p.setFont(QFont("Microsoft YaHei UI", 9))
            p.drawText(
                QRectF(plot.left(), 4.0, plot.width(), 16.0),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                note,
            )

        # Hover vertical cursor & readout tooltip
        if self._hover_idx is not None and 0 <= self._hover_idx < len(self._points):
            hpt, hs = self._points[self._hover_idx]
            guide_col = QColor(pal["text_muted"])
            guide_col.setAlpha(130)
            p.setPen(QPen(guide_col, 1.0, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(hpt.x(), plot.top()), QPointF(hpt.x(), plot.bottom()))

            p.setBrush(QBrush(QColor(pal["surface"])))
            p.setPen(QPen(accent, 2.0))
            p.drawEllipse(hpt, 4.5, 4.5)

            ts_fmt = datetime.fromtimestamp(hs.ts).strftime("%m-%d %H:%M")
            st_lbl = " · 充电中" if hs.status == BatteryStatus.CHARGING.value else (" · 休眠" if hs.status == BatteryStatus.SLEEPING.value else "")
            tip = f"{ts_fmt}  {hs.battery_percent}%{st_lbl}"
            tip_w = max(124.0, len(tip) * 7.2)
            tip_h = 24.0
            tx = min(plot.right() - tip_w, max(plot.left(), hpt.x() - tip_w / 2.0))
            ty = max(6.0, hpt.y() - tip_h - 10.0)
            tip_rect = QRectF(tx, ty, tip_w, tip_h)
            p.setBrush(QBrush(QColor(pal["elevated"])))
            p.setPen(QPen(accent, 1.0))
            p.drawRoundedRect(tip_rect, 6.0, 6.0)
            p.setPen(QColor(pal["text"]))
            p.setFont(QFont("Microsoft YaHei UI", 9, QFont.Weight.DemiBold))
            p.drawText(tip_rect, Qt.AlignmentFlag.AlignCenter, tip)

        p.end()
