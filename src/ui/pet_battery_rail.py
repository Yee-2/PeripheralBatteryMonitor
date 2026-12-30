"""Compact, all-device battery rail used while the floating pet is edge-collapsed."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen

from src.models import DeviceInfo
from src.ui.icons import battery_color, draw_category_pixmap
from src.ui.theme import get_palette


@dataclass(frozen=True, slots=True)
class BatteryRailLayout:
    """Rail size and per-device painting rectangles in local coordinates."""

    size: QSize
    item_rects: tuple[QRectF, ...]
    orientation: str


def _grid_for_edge(edge: str, count: int, available_size: QSize, scale: float) -> tuple[int, int, float]:
    """Return rows, columns and the largest scale factor that fits all cells."""
    available_w = max(1.0, float(available_size.width()))
    available_h = max(1.0, float(available_size.height()))
    base_w = 36.0 * scale
    base_h = 38.0 * scale
    gap = 3.0 * scale
    padding = 4.0 * scale

    candidates: list[tuple[float, int, int]] = []
    if edge in ("left", "right"):
        for rows in range(1, count + 1):
            columns = math.ceil(count / rows)
            inner_w = available_w - 2 * padding - (columns - 1) * gap
            inner_h = available_h - 2 * padding - (rows - 1) * gap
            factor = min(1.0, inner_w / (columns * base_w), inner_h / (rows * base_h))
            if factor > 0:
                candidates.append((factor, rows, columns))
        if candidates:
            factor, rows, columns = max(candidates, key=lambda item: (item[0], item[1]))
            return rows, columns, factor
        return 1, count, 0.25

    for columns in range(1, count + 1):
        rows = math.ceil(count / columns)
        inner_w = available_w - 2 * padding - (columns - 1) * gap
        inner_h = available_h - 2 * padding - (rows - 1) * gap
        factor = min(1.0, inner_w / (columns * base_w), inner_h / (rows * base_h))
        if factor > 0:
            candidates.append((factor, rows, columns))
    if candidates:
        factor, rows, columns = max(candidates, key=lambda item: (item[0], item[2]))
        return rows, columns, factor
    return count, 1, 0.25


def compute_battery_rail_layout(
    edge: str,
    device_count: int,
    available_size: QSize,
    scale: float = 1.0,
    layout_mode: str = "auto",
) -> BatteryRailLayout:
    """Compute compact rail geometry; orient cells toward the dock edge or explicit layout mode."""
    if edge not in ("left", "right", "top", "bottom"):
        raise ValueError(f"Unsupported dock edge: {edge}")
    if device_count < 0:
        raise ValueError("device_count cannot be negative")

    if layout_mode == "vertical":
        effective_edge = "right"
        orientation = "vertical"
    elif layout_mode == "horizontal":
        effective_edge = "bottom"
        orientation = "horizontal"
    else:
        effective_edge = edge
        orientation = "vertical" if edge in ("left", "right") else "horizontal"
    requested_scale = max(0.65, min(1.4, float(scale)))
    if device_count == 0:
        unit_scale = requested_scale
        cell_w = 36.0 * unit_scale
        cell_h = 38.0 * unit_scale
        padding = 4.0 * unit_scale
        width = min(float(available_size.width()), cell_w + 2 * padding)
        height = min(float(available_size.height()), cell_h + 2 * padding)
        return BatteryRailLayout(QSize(max(1, round(width)), max(1, round(height))), (), orientation)

    rows, columns, fit_factor = _grid_for_edge(effective_edge, device_count, available_size, requested_scale)
    unit_scale = requested_scale * fit_factor
    cell_w = 36.0 * unit_scale
    cell_h = 38.0 * unit_scale
    gap = 3.0 * unit_scale
    padding = 4.0 * unit_scale
    width = columns * cell_w + max(0, columns - 1) * gap + 2 * padding
    height = rows * cell_h + max(0, rows - 1) * gap + 2 * padding
    rail_size = QSize(
        max(1, min(available_size.width(), math.ceil(width))),
        max(1, min(available_size.height(), math.ceil(height))),
    )

    item_rects: list[QRectF] = []
    for index in range(device_count):
        if orientation == "vertical":
            column = index // rows
            row = index % rows
        else:
            row = index // columns
            column = index % columns
        x = padding + column * (cell_w + gap)
        y = padding + row * (cell_h + gap)
        item_rects.append(QRectF(x, y, cell_w, cell_h))

    return BatteryRailLayout(rail_size, tuple(item_rects), orientation)


def _draw_empty_handle(painter: QPainter, rect: QRectF, color: QColor) -> None:
    center_x = rect.center().x()
    battery_rect = QRectF(center_x - 4.0, rect.top() + 5.0, 8.0, 16.0)
    painter.setPen(QPen(color, 1.2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(battery_rect, 2.0, 2.0)
    painter.setPen(color)
    painter.setFont(QFont("Microsoft YaHei UI", 7, QFont.Weight.DemiBold))
    painter.drawText(
        QRectF(rect.left(), battery_rect.bottom() + 2, rect.width(), max(9.0, rect.bottom() - battery_rect.bottom() - 4)),
        Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
        "--",
    )


def draw_battery_rail(
    painter: QPainter,
    bounds: QRectF,
    devices: Sequence[DeviceInfo],
    layout: BatteryRailLayout,
    theme: str,
) -> None:
    """Paint an independent icon, mini battery and percentage for every device."""
    palette = get_palette(theme)
    dark = theme != "light"
    surface = QColor(palette["surface"])
    border = QColor(palette["border_strong"])
    text_color = QColor(palette["text"])
    muted = QColor(palette["text_muted"])
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(border, 1.0))
    painter.setBrush(surface)
    painter.drawRoundedRect(bounds.adjusted(0.5, 0.5, -0.5, -0.5), 7.0, 7.0)

    if not devices:
        _draw_empty_handle(painter, bounds.adjusted(3, 3, -3, -3), muted)
        painter.restore()
        return

    for device, cell in zip(devices, layout.item_rects):
        cell_rect = cell.translated(bounds.topLeft())
        is_online = bool(device.is_online)
        color = battery_color(device.battery_percent, device.status) if is_online else muted
        icon_color = text_color if is_online else muted
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette["card"]))
        painter.drawRoundedRect(cell_rect.adjusted(0.7, 0.7, -0.7, -0.7), 5.5, 5.5)

        icon_size = min(12.0, cell_rect.width() * 0.42, cell_rect.height() * 0.28)
        icon = draw_category_pixmap(device.category, max(8, round(icon_size)), icon_color)
        icon_target = QRectF(
            cell_rect.center().x() - icon_size / 2,
            cell_rect.top() + max(1.5, cell_rect.height() * 0.07),
            icon_size,
            icon_size,
        )
        painter.drawPixmap(icon_target, icon, QRectF(icon.rect()))

        battery_w = max(5.0, min(8.0, cell_rect.width() * 0.27))
        battery_h = max(9.0, min(14.0, cell_rect.height() * 0.37))
        battery_rect = QRectF(
            cell_rect.center().x() - battery_w / 2,
            icon_target.bottom() + max(1.0, cell_rect.height() * 0.04),
            battery_w,
            battery_h,
        )
        terminal = QRectF(
            battery_rect.center().x() - battery_w * 0.22,
            battery_rect.top() - 1.5,
            battery_w * 0.44,
            1.5,
        )
        painter.setPen(QPen(border if dark else QColor(palette["text_muted"]), 0.9))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(battery_rect, 1.7, 1.7)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(terminal, 0.7, 0.7)

        percent = device.battery_percent if is_online else None
        is_wired_pwr = is_online and device.status.value == "wired_power" and percent is None
        if percent is not None:
            fill_h = max(1.0, (battery_h - 2.0) * max(0, min(100, percent)) / 100.0)
            fill_rect = QRectF(
                battery_rect.left() + 1.0,
                battery_rect.bottom() - 1.0 - fill_h,
                max(1.0, battery_w - 2.0),
                fill_h,
            )
            painter.drawRoundedRect(fill_rect, 1.0, 1.0)
        elif is_wired_pwr:
            # Distinct filled accent bar distinguishing wired power from unknown battery
            fill_rect = QRectF(
                battery_rect.left() + 1.2,
                battery_rect.center().y() - 1.8,
                max(1.0, battery_w - 2.4),
                3.6,
            )
            painter.drawRoundedRect(fill_rect, 1.0, 1.0)

        if percent is not None:
            label = f"{max(0, min(100, percent))}%"
        elif is_wired_pwr:
            label = "USB"
        else:
            label = "--"
        painter.setPen(color if is_wired_pwr else (text_color if is_online else muted))
        painter.setFont(QFont("Microsoft YaHei UI", max(5, round(cell_rect.height() * 0.165)), QFont.Weight.DemiBold))
        label_rect = QRectF(
            cell_rect.left() + 1.0,
            battery_rect.bottom() + max(0.5, cell_rect.height() * 0.03),
            cell_rect.width() - 2.0,
            max(7.0, cell_rect.bottom() - battery_rect.bottom() - 2.0),
        )
        painter.drawText(
            label_rect,
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
            label,
        )

    painter.restore()
