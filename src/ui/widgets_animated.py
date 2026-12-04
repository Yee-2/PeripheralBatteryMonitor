"""Custom 60fps animated & wheel-safe PyQt6 widgets."""

from __future__ import annotations

import math
from typing import Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    pyqtProperty,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPen,
    QWheelEvent,
)
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QSlider,
    QSpinBox,
    QStyle,
    QStyleOptionSlider,
    QWidget,
)

from src.models import BatteryStatus
from src.ui.icons import battery_color


class NoWheelSlider(QSlider):
    """QSlider that ignores wheel events so outer QScrollArea scrolls safely, and supports click-to-seek."""

    def __init__(self, orientation: Qt.Orientation = Qt.Orientation.Horizontal, parent: Optional[QWidget] = None) -> None:
        super().__init__(orientation, parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.ignore()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.orientation() == Qt.Orientation.Horizontal:
            opt = QStyleOptionSlider()
            self.initStyleOption(opt)
            sr = self.style().subControlRect(
                QStyle.ComplexControl.CC_Slider,
                opt,
                QStyle.SubControl.SC_SliderHandle,
                self,
            )
            pos = event.position().toPoint()
            if not sr.contains(pos):
                groove = self.style().subControlRect(
                    QStyle.ComplexControl.CC_Slider,
                    opt,
                    QStyle.SubControl.SC_SliderGroove,
                    self,
                )
                if groove.width() > 0:
                    half = max(1, sr.width() // 2)
                    span = max(1, groove.width() - sr.width())
                    x = pos.x() - groove.x() - half
                    val = QStyle.sliderValueFromPosition(
                        self.minimum(),
                        self.maximum(),
                        max(0, min(span, x)),
                        span,
                        opt.upsideDown,
                    )
                    self.setValue(val)
        super().mousePressEvent(event)


class NoWheelSpinBox(QSpinBox):
    """QSpinBox that ignores wheel events when unfocused so outer scroll areas never accidentally alter values."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if not self.hasFocus():
            event.ignore()
            return
        super().wheelEvent(event)


class NoWheelComboBox(QComboBox):
    """QComboBox that ignores wheel events when unfocused."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if not self.hasFocus():
            event.ignore()
            return
        super().wheelEvent(event)


class CircularBatteryGauge(QWidget):
    """60fps smooth animated circular battery arc gauge without flicker on identical-value refreshes."""

    def __init__(
        self,
        size: int = 104,
        stroke_width: float = 8.0,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._size = size
        self._stroke = stroke_width
        self._target_pct: Optional[int] = None
        self._display_val: float = 0.0
        self._status: BatteryStatus = BatteryStatus.UNKNOWN
        self._pulse_phase: float = 0.0
        self._is_dark: bool = True
        self._initialized: bool = False

        self.setFixedSize(size, size)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(480)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(45)
        self._pulse_timer.timeout.connect(self._tick_pulse)

    def set_theme(self, is_dark: bool) -> None:
        if self._is_dark != is_dark:
            self._is_dark = is_dark
            self.update()

    def set_state(
        self,
        percent: Optional[int],
        status: BatteryStatus,
        animate: bool = True,
    ) -> None:
        old_pct = self._target_pct
        old_status = self._status
        self._status = status
        self._target_pct = percent

        target = 100.0 if percent is None else float(max(0, min(100, percent)))
        if not self._initialized or not animate:
            self._initialized = True
            self._anim.stop()
            self._display_val = target
        elif old_pct != percent or abs(self._display_val - target) >= 0.5:
            self._anim.stop()
            self._anim.setStartValue(self._display_val if old_pct is not None else 0.0)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self._display_val = target

        if status == BatteryStatus.CHARGING:
            if not self._pulse_timer.isActive():
                self._pulse_timer.start()
        else:
            self._pulse_timer.stop()
            self._pulse_phase = 0.0

        if old_pct != percent or old_status != status or not self._initialized:
            self.update()
        else:
            self.update()

    def _on_anim_value(self, val) -> None:
        self._display_val = float(val)
        self.update()

    def _tick_pulse(self) -> None:
        self._pulse_phase = (self._pulse_phase + 0.14) % math.tau
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        s = float(self._size)
        pad = self._stroke + 4.0
        arc_rect = QRectF(pad, pad, s - 2 * pad, s - 2 * pad)
        accent = battery_color(self._target_pct, self._status)

        if self._status == BatteryStatus.CHARGING:
            alpha = int(45 + 45 * math.sin(self._pulse_phase))
            glow_col = QColor(accent.red(), accent.green(), accent.blue(), alpha)
            p.setPen(QPen(glow_col, self._stroke + 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(arc_rect, 0, 360 * 16)

        track_col = QColor("#1E293B") if self._is_dark else QColor("#E2E8F0")
        p.setPen(QPen(track_col, self._stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(arc_rect, 0, 360 * 16)

        if self._target_pct is None and self._status == BatteryStatus.WIRED_POWER:
            span = 360.0
        else:
            span = max(0.0, min(100.0, self._display_val)) * 3.6

        if span > 0.5:
            p.setPen(QPen(accent, self._stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(arc_rect, 90 * 16, int(-span * 16))

        fg = QColor("#F8FAFC") if self._is_dark else QColor("#0F172A")
        p.setPen(fg)
        if self._target_pct is None:
            txt = "USB" if self._status == BatteryStatus.WIRED_POWER else "--"
            fsize = max(9, int(s * 0.20))
            p.setFont(QFont("Microsoft YaHei UI", fsize, QFont.Weight.Bold))
            p.drawText(QRectF(0, 0, s, s), Qt.AlignmentFlag.AlignCenter, txt)
        else:
            shown = int(round(self._display_val))
            txt = f"{shown}%" if s >= 70 else f"{shown}"
            fsize = max(10, int(s * (0.21 if s >= 70 else 0.27)))
            p.setFont(QFont("Microsoft YaHei UI", fsize, QFont.Weight.Bold))
            y_shift = -s * 0.06 if (s >= 80 and self._status == BatteryStatus.CHARGING) else 0.0
            p.drawText(QRectF(0, y_shift, s, s), Qt.AlignmentFlag.AlignCenter, txt)
            if s >= 80 and self._status == BatteryStatus.CHARGING:
                p.setPen(QColor("#F59E0B") if not self._is_dark else QColor("#FACC15"))
                p.setFont(QFont("Microsoft YaHei UI", max(8, int(s * 0.11)), QFont.Weight.Bold))
                p.drawText(QRectF(0, s * 0.63, s, s * 0.22), Qt.AlignmentFlag.AlignCenter, "充电中")

        p.end()


class AnimatedProgressBar(QWidget):
    """Smooth rounded battery progress bar with shimmer when charging and zero flicker on steady refreshes."""

    def __init__(self, height: int = 7, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(height)
        self._target_val: float = 0.0
        self._display_val: float = 0.0
        self._status: BatteryStatus = BatteryStatus.UNKNOWN
        self._shimmer_pos: float = -0.3
        self._is_dark: bool = True
        self._initialized: bool = False

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(420)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_val)

        self._shimmer_timer = QTimer(self)
        self._shimmer_timer.setInterval(45)
        self._shimmer_timer.timeout.connect(self._tick_shimmer)

    def set_theme(self, is_dark: bool) -> None:
        if self._is_dark != is_dark:
            self._is_dark = is_dark
            self.update()

    def set_state(
        self,
        percent: Optional[int],
        status: BatteryStatus,
        animate: bool = True,
    ) -> None:
        old_status = self._status
        self._status = status
        target = 100.0 if percent is None else float(max(0, min(100, percent)))

        if not self._initialized or not animate:
            self._initialized = True
            self._anim.stop()
            self._target_val = target
            self._display_val = target
            self.update()
        elif abs(self._target_val - target) >= 0.5:
            self._target_val = target
            self._anim.stop()
            self._anim.setStartValue(self._display_val)
            self._anim.setEndValue(target)
            self._anim.start()
        elif old_status != status:
            self.update()

        if status == BatteryStatus.CHARGING:
            if not self._shimmer_timer.isActive():
                self._shimmer_timer.start()
        else:
            if self._shimmer_timer.isActive():
                self._shimmer_timer.stop()
                self._shimmer_pos = -0.3

    def _on_val(self, val) -> None:
        self._display_val = float(val)
        self.update()

    def _tick_shimmer(self) -> None:
        self._shimmer_pos += 0.05
        if self._shimmer_pos > 1.3:
            self._shimmer_pos = -0.3
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = float(self.width())
        h = float(self.height())
        r = h / 2.0

        track = QColor("#0F172A") if self._is_dark else QColor("#E2E8F0")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(track))
        p.drawRoundedRect(QRectF(0, 0, w, h), r, r)

        fill_w = max(0.0, min(w, w * (self._display_val / 100.0)))
        if fill_w > 1.0:
            col = battery_color(int(round(self._target_val)), self._status)
            if self._status == BatteryStatus.CHARGING:
                grad = QLinearGradient(0, 0, fill_w, 0)
                grad.setColorAt(0.0, col)
                s_mid = max(0.05, min(0.95, self._shimmer_pos))
                grad.setColorAt(max(0.0, s_mid - 0.12), col)
                grad.setColorAt(s_mid, col.lighter(145))
                grad.setColorAt(min(1.0, s_mid + 0.12), col)
                grad.setColorAt(1.0, col)
                p.setBrush(QBrush(grad))
            else:
                p.setBrush(QBrush(col))
            p.drawRoundedRect(QRectF(0, 0, fill_w, h), r, r)
        p.end()


class LivePulseDot(QWidget):
    """Breathing emerald dot indicating active live monitoring."""

    def __init__(self, size: int = 12, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._size = size
        self._phase = 0.0
        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.15) % math.tau
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = self._size / 2.0
        pulse = 0.5 + 0.5 * math.sin(self._phase)
        halo_r = c * (0.55 + 0.40 * pulse)
        halo_alpha = int(45 + 75 * (1.0 - pulse))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(16, 185, 129, halo_alpha)))
        p.drawEllipse(QPointF(c, c), halo_r, halo_r)
        p.setBrush(QBrush(QColor("#10B981")))
        p.drawEllipse(QPointF(c, c), c * 0.42, c * 0.42)
        p.end()


class AnimatedToggleSwitch(QCheckBox):
    """Fluent-style animated pill toggle switch."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._offset = 1.0 if self.isChecked() else 0.0
        self._is_dark = True
        self._anim = QPropertyAnimation(self, b"thumb_offset", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate_toggle)

    def set_theme(self, is_dark: bool) -> None:
        if self._is_dark != is_dark:
            self._is_dark = is_dark
            self.update()

    def sizeHint(self) -> QSize:
        return QSize(46, 24)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    @pyqtProperty(float)
    def thumb_offset(self) -> float:
        return self._offset

    @thumb_offset.setter
    def thumb_offset(self, val: float) -> None:
        self._offset = float(val)
        self.update()

    def _animate_toggle(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def setCheckedNoAnim(self, checked: bool) -> None:
        self.blockSignals(True)
        self.setChecked(checked)
        self._offset = 1.0 if checked else 0.0
        self.blockSignals(False)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = 44.0, 22.0
        y0 = (self.height() - h) / 2.0
        track_rect = QRectF(1, y0, w, h)

        off_col = QColor("#334155") if self._is_dark else QColor("#CBD5E1")
        on_col = QColor("#0EA5E9")
        r = int(off_col.red() + (on_col.red() - off_col.red()) * self._offset)
        g = int(off_col.green() + (on_col.green() - off_col.green()) * self._offset)
        b = int(off_col.blue() + (on_col.blue() - off_col.blue()) * self._offset)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(r, g, b)))
        p.drawRoundedRect(track_rect, h / 2.0, h / 2.0)

        knob_d = 16.0
        knob_x = 4.0 + (w - knob_d - 6.0) * self._offset
        knob_y = y0 + (h - knob_d) / 2.0
        p.setBrush(QBrush(QColor("#FFFFFF")))
        p.drawEllipse(QRectF(knob_x, knob_y, knob_d, knob_d))
        p.end()


class AnimatedToast(QFrame):
    """Floating bottom-center feedback pill with smooth fade-in and fade-out."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("ToastBanner")
        self.hide()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 9, 16, 9)
        layout.setSpacing(8)
        self._dot = QLabel("●")
        self._label = QLabel("")
        self._label.setStyleSheet("font-size: 12px; font-weight: 600; color: #F8FAFC;")
        layout.addWidget(self._dot)
        layout.addWidget(self._label)

        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)

        self._fade = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade.setDuration(220)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.finished.connect(self._on_fade_done)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.setInterval(2600)
        self._hide_timer.timeout.connect(self._fade_out)
        self._hiding = False

    def show_message(self, message: str, ok: bool = True) -> None:
        color = "#10B981" if ok else "#F59E0B"
        self._dot.setStyleSheet(f"color: {color}; font-size: 12px;")
        self._label.setText(message)
        self.adjustSize()
        self._reposition()

        self._hiding = False
        self.show()
        self.raise_()
        self._fade.stop()
        self._fade.setStartValue(float(self._opacity.opacity()))
        self._fade.setEndValue(1.0)
        self._fade.start()
        self._hide_timer.start()

    def _reposition(self) -> None:
        p = self.parentWidget()
        if p is not None:
            x = max(16, (p.width() - self.width()) // 2)
            y = max(16, p.height() - self.height() - 20)
            self.move(x, y)

    def _fade_out(self) -> None:
        self._hiding = True
        self._fade.stop()
        self._fade.setStartValue(float(self._opacity.opacity()))
        self._fade.setEndValue(0.0)
        self._fade.start()

    def _on_fade_done(self) -> None:
        if self._hiding and self._opacity.opacity() <= 0.05:
            self.hide()
