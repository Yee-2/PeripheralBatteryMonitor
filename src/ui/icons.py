"""High-DPI Lucide SVG UI icons, vector peripheral glyphs, dynamic tray battery icon, and .ico builder."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtSvg import QSvgRenderer

from src.models import BatteryStatus, ConnectionType, DeviceCategory

APP_ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
_APP_ICON_ASSET_REL = "assets/app_icon_v32.png"


def is_light_taskbar() -> bool:
    """Detect Windows light vs dark taskbar so tray cat-ear silhouette stays crisp."""
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            0,
            winreg.KEY_READ,
        ) as key:
            val, _ = winreg.QueryValueEx(key, "SystemUsesLightTheme")
            return int(val) == 1
    except Exception:
        return False


def battery_color(percent: Optional[int], status: BatteryStatus) -> QColor:
    if status == BatteryStatus.WIRED_POWER:
        return QColor("#3B82F6")
    if status == BatteryStatus.SLEEPING:
        return QColor("#94A3B8")
    if percent is None:
        return QColor("#8B91B8")
    if status == BatteryStatus.FULL:
        return QColor("#18C98D")
    if percent == 0 or percent <= 20:
        return QColor("#F05252")
    if percent <= 45:
        return QColor("#F59E0B")
    return QColor("#18C98D")


def connection_color(conn: ConnectionType) -> QColor:
    return {
        ConnectionType.BLUETOOTH: QColor("#4645EB"),
        ConnectionType.WIRELESS_24G: QColor("#6366F1"),
        ConnectionType.WIRED: QColor("#3B82F6"),
    }.get(conn, QColor("#64748B"))


# Standard Lucide 24x24 stroke-2 geometry paths
_LUCIDE_SVGS: dict[str, str] = {
    "refresh": (
        '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/>'
        '<path d="M21 3v5h-5"/>'
        '<path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/>'
        '<path d="M8 16H3v5"/>'
    ),
    "settings": (
        '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/>'
        '<circle cx="12" cy="12" r="3"/>'
    ),
    "tray_hide": (
        '<rect width="18" height="18" x="3" y="3" rx="3"/>'
        '<path d="M3 15h18"/>'
        '<path d="M12 7v5"/>'
        '<path d="m9 10 3 3 3-3"/>'
    ),
    "pin": (
        '<path d="M12 17v5"/>'
        '<path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>'
    ),
    "pin_filled": (
        '<path d="M12 17v5"/>'
        '<path fill="{color}" d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>'
    ),
    "rename": (
        '<path d="M12 20h9"/>'
        '<path d="M16.376 3.622a1 1 0 0 1 3.002 3.002L7.368 18.635a2 2 0 0 1-.855.506l-2.872.838a.5.5 0 0 1-.62-.62l.838-2.872a2 2 0 0 1 .506-.854z"/>'
    ),
    "image": (
        '<rect width="18" height="18" x="3" y="3" rx="3" ry="3"/>'
        '<circle cx="9" cy="9" r="2"/>'
        '<path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>'
    ),
    "folder": (
        '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>'
    ),
    "download": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="7 10 12 15 17 10"/>'
        '<line x1="12" x2="12" y1="15" y2="3"/>'
    ),
    "pet": (
        '<path d="M12 5c.67 0 1.35.09 2 .26 1.78-2 5.03-2.84 6.42-2.26 1.4.58-.42 7-.42 7 .57 1.07 1 2.24 1 3.44C21 17.9 16.97 21 12 21s-9-3.1-9-7.56c0-1.25.5-2.4 1-3.44 0 0-1.89-6.42-.5-7 1.39-.58 4.72.23 6.5 2.23A9.04 9.04 0 0 1 12 5Z"/>'
        '<path d="M8 14v.5"/>'
        '<path d="M16 14v.5"/>'
        '<path d="M11.25 16.25h1.5L12 17l-.75-.75Z"/>'
    ),
    "theme_dark": (
        '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>'
    ),
    "theme_light": (
        '<circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2v2"/>'
        '<path d="M12 20v2"/>'
        '<path d="m4.93 4.93 1.41 1.41"/>'
        '<path d="m17.66 17.66 1.41 1.41"/>'
        '<path d="M2 12h2"/>'
        '<path d="M20 12h2"/>'
        '<path d="m6.34 17.66-1.41 1.41"/>'
        '<path d="m19.07 4.93-1.41 1.41"/>'
    ),
    "save": (
        '<path d="M21.801 10A10 10 0 1 1 17 3.335"/>'
        '<path d="m9 11 3 3L22 4"/>'
    ),
    "undo": (
        '<path d="M3 7v6h6"/>'
        '<path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/>'
    ),
    "bolt": (
        '<path fill="{color}" d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>'
    ),
    "sleep": (
        '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9"/>'
        '<path d="M19 3v4"/>'
        '<path d="M21 5h-4"/>'
    ),
    "warning": (
        '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/>'
        '<path d="M12 9v4"/>'
        '<path d="M12 17h.01"/>'
    ),
    "bluetooth": (
        '<path d="m7 7 10 10-5 5V2l5 5L7 17"/>'
    ),
    "wireless_24g": (
        '<path d="M12 20h.01"/>'
        '<path d="M8.5 16.429a5 5 0 0 1 7 0"/>'
        '<path d="M5 12.859a10 10 0 0 1 14 0"/>'
        '<path d="M2 8.82a15 15 0 0 1 20 0"/>'
    ),
    "wired": (
        '<path d="M12 22v-5"/>'
        '<path d="M9 8V2"/>'
        '<path d="M15 8V2"/>'
        '<path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/>'
    ),
    "mouse": (
        '<rect x="6" y="3" width="12" height="18" rx="6"/>'
        '<path d="M12 7v4"/>'
    ),
    "headset": (
        '<path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3"/>'
    ),
    "keyboard": (
        '<rect width="20" height="14" x="2" y="5" rx="2.5"/>'
        '<path d="M6 9h.01"/>'
        '<path d="M10 9h.01"/>'
        '<path d="M14 9h.01"/>'
        '<path d="M18 9h.01"/>'
        '<path d="M6 12h.01"/>'
        '<path d="M10 12h.01"/>'
        '<path d="M14 12h.01"/>'
        '<path d="M18 12h.01"/>'
        '<path d="M7 15h10"/>'
    ),
    "all_devices": (
        '<rect width="7" height="7" x="3" y="3" rx="1.5"/>'
        '<rect width="7" height="7" x="14" y="3" rx="1.5"/>'
        '<rect width="7" height="7" x="14" y="14" rx="1.5"/>'
        '<rect width="7" height="7" x="3" y="14" rx="1.5"/>'
    ),
    "open_window": (
        '<path d="M15 3h6v6"/>'
        '<path d="M10 14 21 3"/>'
        '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>'
    ),
    "close": (
        '<path d="M18 6 6 18"/>'
        '<path d="m6 6 12 12"/>'
    ),
    "lock": (
        '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/>'
        '<path d="M7 11V7a5 5 0 0 1 10 0v4"/>'
    ),
    "unlock": (
        '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/>'
        '<path d="M7 11V7a5 5 0 0 1 9.9-1"/>'
    ),
    "dock_edge": (
        '<rect width="18" height="18" x="3" y="3" rx="2.5"/>'
        '<path d="M15 3v18"/>'
        '<path fill="{color}" d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4z" opacity="0.35"/>'
    ),
    "minus": (
        '<path d="M5 12h14"/>'
    ),
    "plus": (
        '<path d="M5 12h14"/>'
        '<path d="M12 5v14"/>'
    ),
    "chevron_down": (
        '<path d="m6 9 6 6 6-6"/>'
    ),
    "check": (
        '<path d="M20 6 9 17l-5-5"/>'
    ),
    "sidebar_strip": (
        '<rect width="18" height="18" x="3" y="3" rx="2.5"/>'
        '<path d="M15 3v18"/>'
        '<path d="M18 7v10"/>'
    ),
    "cpu": (
        '<rect width="16" height="16" x="4" y="4" rx="2"/>'
        '<rect width="6" height="6" x="9" y="9" rx="1"/>'
        '<path d="M15 2v2"/><path d="M15 20v2"/>'
        '<path d="M2 15h2"/><path d="M2 9h2"/>'
        '<path d="M20 15h2"/><path d="M20 9h2"/>'
        '<path d="M9 2v2"/><path d="M9 20v2"/>'
    ),
    "activity": (
        '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>'
    ),
    "star": (
        '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>'
    ),
    "star_filled": (
        '<polygon fill="{color}" points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>'
    ),
    "eye_off": (
        '<path d="M9.88 9.88a3 3 0 1 0 4.24 4.24"/>'
        '<path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68"/>'
        '<path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/>'
        '<line x1="2" x2="22" y1="2" y2="22"/>'
    ),
    "history": (
        '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>'
        '<path d="M3 3v5h5"/>'
        '<path d="M12 7v5l4 2"/>'
    ),
    "info": (
        '<circle cx="12" cy="12" r="10"/>'
        '<path d="M12 16v-4"/>'
        '<path d="M12 8h.01"/>'
    ),
    "copy": (
        '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/>'
        '<path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>'
    ),
    "upload": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="17 8 12 3 7 8"/>'
        '<line x1="12" x2="12" y1="3" y2="15"/>'
    ),
    "arrow_up": (
        '<path d="m18 15-6-6-6 6"/>'
    ),
    "arrow_down": (
        '<path d="m6 9 6 6 6-6"/>'
    ),
    "bell": (
        '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/>'
        '<path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>'
    ),
    "shield": (
        '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>'
    ),
    "search": (
        '<circle cx="11" cy="11" r="8"/>'
        '<path d="m21 21-4.3-4.3"/>'
    ),
    "sliders": (
        '<line x1="4" x2="4" y1="21" y2="14"/><line x1="4" x2="4" y1="10" y2="3"/>'
        '<line x1="12" x2="12" y1="21" y2="12"/><line x1="12" x2="12" y1="8" y2="3"/>'
        '<line x1="20" x2="20" y1="21" y2="16"/><line x1="20" x2="20" y1="12" y2="3"/>'
        '<line x1="2" x2="6" y1="14" y2="14"/><line x1="10" x2="14" y1="8" y2="8"/>'
        '<line x1="18" x2="22" y1="16" y2="16"/>'
    ),
    "more": (
        '<circle cx="12" cy="12" r="1.4" fill="{color}"/>'
        '<circle cx="19" cy="12" r="1.4" fill="{color}"/>'
        '<circle cx="5" cy="12" r="1.4" fill="{color}"/>'
    ),
    "plug": (
        '<path d="M12 22v-5"/>'
        '<path d="M9 8V2"/>'
        '<path d="M15 8V2"/>'
        '<path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/>'
    ),
}

_UI_ICON_CACHE: dict[tuple[str, int, str, float], QPixmap] = {}


def render_ui_pixmap(
    name: str,
    size: int = 16,
    color: str | QColor = "#E2E8F0",
    dpr: float = 2.0,
) -> QPixmap:
    """Render a crisp high-DPI Lucide vector UI icon via QSvgRenderer."""
    qcol = QColor(color)
    hex_col = qcol.name(QColor.NameFormat.HexRgb)
    scale = max(1.0, float(dpr))
    cache_key = (name, int(size), qcol.name(QColor.NameFormat.HexArgb), scale)
    cached = _UI_ICON_CACHE.get(cache_key)
    if cached is not None and not cached.isNull():
        return cached

    px = max(1, int(round(size * scale)))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(scale)

    body = _LUCIDE_SVGS.get(name, _LUCIDE_SVGS["all_devices"]).format(color=hex_col)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
        f'viewBox="0 0 24 24" fill="none" stroke="{hex_col}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(p, QRectF(0, 0, float(size), float(size)))
    p.end()

    if len(_UI_ICON_CACHE) >= 256:
        _UI_ICON_CACHE.pop(next(iter(_UI_ICON_CACHE)))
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
    name_map = {
        DeviceCategory.MOUSE: "mouse",
        DeviceCategory.HEADSET: "headset",
        DeviceCategory.KEYBOARD: "keyboard",
    }
    icon_name = name_map.get(category)
    if icon_name:
        return render_ui_pixmap(icon_name, size=size, color=color or QColor("#E2E8F0"))

    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    fg = color or QColor("#E2E8F0")
    p.setPen(QPen(fg, max(1.6, size * 0.065), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    s = float(size)
    p.drawRoundedRect(QRectF(s * 0.18, s * 0.30, s * 0.56, s * 0.40), s * 0.07, s * 0.07)
    p.setBrush(QBrush(fg))
    p.drawRoundedRect(QRectF(s * 0.74, s * 0.42, s * 0.08, s * 0.16), s * 0.02, s * 0.02)
    p.drawRoundedRect(QRectF(s * 0.25, s * 0.37, s * 0.32, s * 0.26), s * 0.03, s * 0.03)
    p.end()
    return pm


def _resolve_icon_asset(rel_path: str) -> Optional[Path]:
    import sys

    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / rel_path)
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.append(exe_dir / "_internal" / rel_path)
        candidates.append(exe_dir / rel_path)
    candidates.append(Path(__file__).resolve().parent.parent.parent / rel_path)
    for p in candidates:
        if p.exists():
            return p
    return None


def _build_cat_ear_tray_svg(
    percent: Optional[int],
    status: BatteryStatus,
    *,
    is_online: bool = True,
    light_taskbar: bool = False,
) -> str:
    """Build exact 16x16 grid SVG matching PBM-Tray-v32.svg for razor-sharp 16px/20px rendering."""
    shell = "#4645EB" if light_taskbar else "#F2F3FF"
    inner_bg = "#121934"

    if not is_online:
        # Offline: crisp muted X inside cat-ear housing
        glyph = '<path d="M6 7.5L10 11.5M10 7.5L6 11.5" stroke="#CBD0E2" stroke-width="1.6" stroke-linecap="round"/>'
    elif status == BatteryStatus.CHARGING:
        # Charging: bright yellow lightning bolt
        glyph = '<path d="M8.2 5.2H11L9 8.2H12L6.2 13.8L7.2 9.8H4.4Z" fill="#FFDA68"/>'
    elif status == BatteryStatus.WIRED_POWER and percent is None:
        # Wired power: sky-blue plug
        glyph = (
            '<path d="M6 6.2V9M10 6.2V9M8 10.6V13" stroke="#81CFFF" stroke-width="1.6" stroke-linecap="round"/>'
            '<path d="M4.2 8.2H11.8Q11.8 11.2 8 11.2T4.2 8.2Z" fill="#81CFFF"/>'
        )
    elif percent is None:
        # Unknown battery: clean horizontal dash
        glyph = '<rect x="4.8" y="8.6" width="6.4" height="2" rx="1" fill="#D5D8F7"/>'
    elif status == BatteryStatus.SLEEPING:
        # Sleeping: muted dash + tiny bar hint
        glyph = '<rect x="4.8" y="8.8" width="6.4" height="1.8" rx="0.9" fill="#94A3B8"/>'
    elif percent <= 20:
        # Low battery: coral red 1 bar
        glyph = '<rect x="4.8" y="7.8" width="2.2" height="3.4" rx="0.5" fill="#FF776C"/>'
    elif percent <= 50:
        # Medium battery: warm amber bars
        glyph = (
            '<rect x="4.8" y="7.8" width="2.0" height="3.4" rx="0.5" fill="#FFA838"/>'
            '<rect x="7.4" y="7.8" width="2.0" height="3.4" rx="0.5" fill="#FFA838"/>'
        )
    elif percent >= 80:
        # Healthy high battery: mint green full bars
        glyph = (
            '<rect x="4.6" y="7.8" width="1.9" height="3.4" rx="0.4" fill="#42F1BB"/>'
            '<rect x="7.0" y="7.8" width="1.9" height="3.4" rx="0.4" fill="#42F1BB"/>'
            '<rect x="9.4" y="7.8" width="1.9" height="3.4" rx="0.4" fill="#42F1BB"/>'
        )
    else:
        # Normal battery (51..79%): mint green 2 bars
        glyph = (
            '<rect x="4.8" y="7.8" width="2.5" height="3.4" rx="0.5" fill="#42F1BB"/>'
            '<rect x="8.1" y="7.8" width="2.5" height="3.4" rx="0.5" fill="#42F1BB"/>'
        )

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
        f'<path d="M1.5 7V2Q1.5 1 2.5 1.5L6 4H10L13.5 1.5Q14.5 1 14.5 2V7Q16.5 15 11 15H5Q-.5 15 1.5 7Z" fill="{shell}"/>'
        f'<rect x="2.8" y="5.8" width="10.4" height="7.4" rx="2" fill="{inner_bg}"/>'
        f'{glyph}'
        '</svg>'
    )


def render_tray_pixmap(
    percent: Optional[int],
    status: BatteryStatus = BatteryStatus.UNKNOWN,
    *,
    size: int = 64,
    display_mode: str = "smart",
    category: Optional[DeviceCategory] = None,
    is_online: bool = True,
    light_taskbar: Optional[bool] = None,
) -> QPixmap:
    """Render a crisp tray pixmap across 4 display modes and 6 dynamic battery states."""
    use_light = is_light_taskbar() if light_taskbar is None else bool(light_taskbar)

    if display_mode == "brand":
        return create_app_pixmap(size)

    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    if display_mode == "numeric":
        bg = QColor("#FFFFFF") if use_light else QColor("#121934")
        bd = QColor("#4645EB") if use_light else QColor("#5B5BFF")
        fg = QColor("#11152D") if use_light else QColor("#F2F3FF")
        accent = battery_color(percent, status) if is_online else QColor("#94A3B8")
        s = float(size)
        pad = max(1.0, s * 0.05)
        p.setBrush(QBrush(bg))
        p.setPen(QPen(bd, max(1.5, s * 0.055)))
        p.drawRoundedRect(QRectF(pad, pad, s - 2 * pad, s - 2 * pad), s * 0.22, s * 0.22)

        if not is_online:
            txt = "×"
        elif status == BatteryStatus.WIRED_POWER and percent is None:
            # Crisp unambiguous plug glyph instead of letter "U"
            txt = ""
            plug_col = QColor("#2563EB") if use_light else QColor("#81CFFF")
            plug_svg = (
                f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
                f'fill="none" stroke="{plug_col.name()}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">'
                '<path d="M12 22v-5"/><path d="M9 8V2"/><path d="M15 8V2"/>'
                '<path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/></svg>'
            )
            pr = QSvgRenderer(QByteArray(plug_svg.encode("utf-8")))
            ps = s * 0.60
            pr.render(p, QRectF((s - ps) / 2.0, s * 0.12, ps, ps))
        elif percent is None:
            txt = "--"
        elif percent >= 100:
            txt = "99" if size <= 20 else "100"
        else:
            txt = f"{max(0, min(99, int(percent)))}"

        if txt:
            fsize = max(8, int(round(s * (0.46 if len(txt) <= 2 else 0.36))))
            p.setFont(QFont("Microsoft YaHei UI", fsize, QFont.Weight.Bold))
            p.setPen(fg)
            p.drawText(QRectF(0, -s * 0.04, s, s * 0.86), Qt.AlignmentFlag.AlignCenter, txt)

        # Bottom thin status strip
        bar_h = max(2.0, s * 0.13)
        bar_w = s * 0.72
        ratio = 0.0 if (percent is None or not is_online) else max(0.14, min(1.0, percent / 100.0))
        if status == BatteryStatus.WIRED_POWER:
            ratio = 1.0
        bx = (s - bar_w) / 2.0
        by = s - bar_h - max(2.0, s * 0.10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#CBD5E1") if use_light else QColor("#2A3050")))
        p.drawRoundedRect(QRectF(bx, by, bar_w, bar_h), bar_h / 2.0, bar_h / 2.0)
        if ratio > 0:
            p.setBrush(QBrush(accent))
            p.drawRoundedRect(QRectF(bx, by, bar_w * ratio, bar_h), bar_h / 2.0, bar_h / 2.0)
        p.end()
        return pm

    if display_mode == "device" and category is not None:
        shell = "#1E2240" if use_light else "#F2F3FF"
        dot_col = battery_color(percent, status) if is_online else QColor("#94A3B8")
        icon_pm = draw_category_pixmap(category, max(12, int(round(size * 0.82))), QColor(shell))
        p.drawPixmap(
            QRectF(size * 0.06, size * 0.04, size * 0.82, size * 0.82),
            icon_pm,
            QRectF(icon_pm.rect()),
        )
        # Status dot badge on bottom-right
        d_sz = max(5.0, size * 0.34)
        d_rect = QRectF(size - d_sz - size * 0.03, size - d_sz - size * 0.03, d_sz, d_sz)
        p.setBrush(QBrush(dot_col))
        p.setPen(QPen(QColor("#FFFFFF") if use_light else QColor("#121934"), max(1.0, size * 0.05)))
        p.drawEllipse(d_rect)
        p.end()
        return pm

    # Default "smart" mode: exact v3.2.0 cat-ear dynamic SVG icon!
    svg = _build_cat_ear_tray_svg(
        percent,
        status,
        is_online=is_online,
        light_taskbar=use_light,
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    renderer.render(p, QRectF(0, 0, float(size), float(size)))
    p.end()
    return pm


def create_tray_icon(
    percent: Optional[int],
    status: BatteryStatus = BatteryStatus.UNKNOWN,
    *,
    display_mode: str = "smart",
    category: Optional[DeviceCategory] = None,
    is_online: bool = True,
    light_taskbar: Optional[bool] = None,
) -> QIcon:
    """Create a multi-size crisp dynamic system tray icon (16/20/24/32/48px, cached)."""
    use_light = is_light_taskbar() if light_taskbar is None else bool(light_taskbar)
    cat_key = category.value if category is not None else ""
    key = (
        percent,
        status.value if hasattr(status, "value") else str(status),
        display_mode,
        cat_key,
        bool(is_online),
        use_light,
    )
    cached = _TRAY_ICON_CACHE.get(key)
    if cached is not None:
        return cached

    icon = QIcon()
    for sz in (16, 20, 24, 32, 48):
        icon.addPixmap(
            render_tray_pixmap(
                percent,
                status,
                size=sz,
                display_mode=display_mode,
                category=category,
                is_online=is_online,
                light_taskbar=use_light,
            )
        )
    if len(_TRAY_ICON_CACHE) >= 64:
        _TRAY_ICON_CACHE.pop(next(iter(_TRAY_ICON_CACHE)))
    _TRAY_ICON_CACHE[key] = icon
    return icon


_TRAY_ICON_CACHE: dict[tuple, QIcon] = {}
_APP_ICON_CACHE: Optional[QIcon] = None
_APP_PIXMAP_CACHE: dict[int, QPixmap] = {}


def create_app_pixmap(size: int = 256) -> QPixmap:
    """Load the official v3.2.0 blue-purple cat-ear battery icon PNG (cached, vector fallback)."""
    sz = max(1, int(size))
    cached = _APP_PIXMAP_CACHE.get(sz)
    if cached is not None and not cached.isNull():
        return cached

    asset_path = _resolve_icon_asset(_APP_ICON_ASSET_REL)
    if asset_path is not None:
        raw = QPixmap(str(asset_path))
        if not raw.isNull():
            scaled = raw.scaled(
                sz,
                sz,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            _APP_PIXMAP_CACHE[sz] = scaled
            return scaled

    # Fallback vector cat-ear battery icon matching the v3.2.0 blue-purple identity
    pm = QPixmap(sz, sz)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = float(sz)
    bg = QRectF(s * 0.04, s * 0.04, s * 0.92, s * 0.92)
    p.setBrush(QBrush(QColor("#3E32EB")))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(bg, s * 0.24, s * 0.24)
    svg = _build_cat_ear_tray_svg(100, BatteryStatus.FULL, is_online=True, light_taskbar=False)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    renderer.render(p, QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76))
    p.end()
    _APP_PIXMAP_CACHE[sz] = pm
    return pm


def create_app_icon() -> QIcon:
    global _APP_ICON_CACHE
    if _APP_ICON_CACHE is None:
        icon = QIcon()
        for sz in APP_ICON_SIZES:
            icon.addPixmap(create_app_pixmap(sz))
        _APP_ICON_CACHE = icon
    return _APP_ICON_CACHE


def generate_app_ico(output_path: Path) -> Path:
    """Build multi-resolution Windows .ico (16..256px) directly from the v3.2.0 cat-ear PNG."""
    from io import BytesIO

    from PIL import Image

    asset_path = _resolve_icon_asset(_APP_ICON_ASSET_REL)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if asset_path is not None:
        img = Image.open(asset_path).convert("RGBA")
        img.save(
            output_path,
            format="ICO",
            sizes=[(sz, sz) for sz in APP_ICON_SIZES],
        )
        return output_path

    # Fallback if PNG asset missing
    pm = create_app_pixmap(256)
    qbuf = QBuffer()
    qbuf.open(QIODevice.OpenModeFlag.WriteOnly)
    pm.save(qbuf, "PNG")
    raw_png = bytes(qbuf.data())
    qbuf.close()
    img = Image.open(BytesIO(raw_png)).convert("RGBA")
    img.save(
        output_path,
        format="ICO",
        sizes=[(sz, sz) for sz in APP_ICON_SIZES],
    )
    return output_path
