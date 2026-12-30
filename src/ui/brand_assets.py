"""Brand PNG icon generator, resolver, and product+brand composite artwork."""

from __future__ import annotations

import math
import sys
from pathlib import Path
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
)

from src.models import DeviceCategory, DeviceInfo

BRAND_COLORS: dict[str, tuple[str, str, str]] = {
    # slug: (bg_start, bg_end, fg_accent)
    "logitech": ("#0077C8", "#00B8FC", "#FFFFFF"),
    "mchose": ("#E11D48", "#FB7185", "#FFFFFF"),
    "razer": ("#064E1B", "#22C55E", "#4ADE80"),
    "corsair": ("#CA8A04", "#FACC15", "#111827"),
    "steelseries": ("#C2410C", "#F97316", "#FFFFFF"),
    "hyperx": ("#991B1B", "#EF4444", "#FFFFFF"),
    "asus_rog": ("#7F1D1D", "#DC2626", "#FCA5A5"),
    "apple": ("#1E293B", "#475569", "#F8FAFC"),
    "sony": ("#0F172A", "#334155", "#FFFFFF"),
    "vgn": ("#4F46E5", "#38BDF8", "#FFFFFF"),
    "atk": ("#0F172A", "#F43F5E", "#FFFFFF"),
    "keychron": ("#334155", "#64748B", "#F97316"),
    "rapoo": ("#0369A1", "#0EA5E9", "#FFFFFF"),
    "bose": ("#18181B", "#3F3F46", "#FAFAFA"),
    "jbl": ("#EA580C", "#F97316", "#FFFFFF"),
    "sennheiser": ("#0C4A6E", "#0284C7", "#FFFFFF"),
    "edifier": ("#1E1B4B", "#6366F1", "#FFFFFF"),
    "xiaomi": ("#EA580C", "#FB923C", "#FFFFFF"),
    "huawei": ("#B91C1C", "#EF4444", "#FFFFFF"),
    "microsoft": ("#1E3A8A", "#2563EB", "#FFFFFF"),
    "samsung": ("#1D4ED8", "#3B82F6", "#FFFFFF"),
    "wooting": ("#CA8A04", "#FACC15", "#0F172A"),
    "dareu": ("#9A3412", "#EA580C", "#FFFFFF"),
    "akko": ("#7E22CE", "#EC4899", "#FFFFFF"),
    "pulsar": ("#0F766E", "#14B8A6", "#FFFFFF"),
    "lamzu": ("#0369A1", "#22D3EE", "#FFFFFF"),
    "generic": ("#1E293B", "#334155", "#38BDF8"),
}

_BRAND_KEYWORDS_TO_SLUG: list[tuple[str, str]] = [
    ("logitech", "logitech"),
    ("mchose", "mchose"),
    ("razer", "razer"),
    ("corsair", "corsair"),
    ("steelseries", "steelseries"),
    ("hyperx", "hyperx"),
    ("asus", "asus_rog"),
    ("rog", "asus_rog"),
    ("apple", "apple"),
    ("beats", "apple"),
    ("sony", "sony"),
    ("vxe", "vgn"),
    ("vgn", "vgn"),
    ("atk", "atk"),
    ("keychron", "keychron"),
    ("lemokey", "keychron"),
    ("rapoo", "rapoo"),
    ("bose", "bose"),
    ("jbl", "jbl"),
    ("sennheiser", "sennheiser"),
    ("epos", "sennheiser"),
    ("edifier", "edifier"),
    ("xiaomi", "xiaomi"),
    ("huawei", "huawei"),
    ("microsoft", "microsoft"),
    ("samsung", "samsung"),
    ("wooting", "wooting"),
    ("dareu", "dareu"),
    ("akko", "akko"),
    ("monsgeek", "akko"),
    ("pulsar", "pulsar"),
    ("lamzu", "lamzu"),
]

_PIXMAP_CACHE: dict[tuple[str, int], QPixmap] = {}
_PIXMAP_CACHE_LIMIT = 32


def _cache_brand_pixmap(key: tuple[str, int], pixmap: QPixmap) -> QPixmap:
    if key not in _PIXMAP_CACHE and len(_PIXMAP_CACHE) >= _PIXMAP_CACHE_LIMIT:
        _PIXMAP_CACHE.pop(next(iter(_PIXMAP_CACHE)))
    _PIXMAP_CACHE[key] = pixmap
    return pixmap


def brand_to_slug(brand: str) -> str:
    low = (brand or "").strip().lower()
    for kw, slug in _BRAND_KEYWORDS_TO_SLUG:
        if kw in low:
            return slug
    return "generic"


def get_brand_accent(brand: str) -> QColor:
    slug = brand_to_slug(brand)
    _, bg2, _ = BRAND_COLORS.get(slug, BRAND_COLORS["generic"])
    return QColor(bg2)


def resolve_asset_path(rel_path: str) -> Optional[Path]:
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


def render_brand_logo_pixmap(slug: str, size: int = 128) -> QPixmap:
    """Draw a high-resolution vector brand badge pixmap."""
    if slug not in BRAND_COLORS:
        slug = "generic"
    c1, c2, fg_hex = BRAND_COLORS[slug]
    fg = QColor(fg_hex)

    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    s = float(size)
    grad = QLinearGradient(0, 0, s, s)
    grad.setColorAt(0.0, QColor(c1))
    grad.setColorAt(1.0, QColor(c2))

    # Rounded badge card
    rect = QRectF(s * 0.04, s * 0.04, s * 0.92, s * 0.92)
    p.setBrush(QBrush(grad))
    p.setPen(QPen(QColor(255, 255, 255, 65), max(1.5, s * 0.025)))
    p.drawRoundedRect(rect, s * 0.24, s * 0.24)

    # Subtle top sheen
    sheen = QPainterPath()
    sheen.addRoundedRect(QRectF(s * 0.06, s * 0.06, s * 0.88, s * 0.40), s * 0.20, s * 0.20)
    p.fillPath(sheen, QColor(255, 255, 255, 28))

    pen = QPen(fg, max(2.2, s * 0.075), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if slug == "logitech":
        # Stylized G arc + center bar
        p.drawArc(QRectF(s * 0.24, s * 0.24, s * 0.52, s * 0.52), 40 * 16, 280 * 16)
        p.drawLine(QPointF(s * 0.52, s * 0.52), QPointF(s * 0.74, s * 0.52))
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.06, s * 0.06)

    elif slug == "mchose":
        # Sharp esports M wing emblem
        path = QPainterPath()
        path.moveTo(s * 0.20, s * 0.74)
        path.lineTo(s * 0.26, s * 0.28)
        path.lineTo(s * 0.50, s * 0.56)
        path.lineTo(s * 0.74, s * 0.28)
        path.lineTo(s * 0.80, s * 0.74)
        p.drawPath(path)

    elif slug == "razer":
        # Triple glowing geometric arcs inside neon ring
        p.setPen(QPen(fg, max(2.0, s * 0.055), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56))
        for deg in (0, 120, 240):
            rad = math.radians(deg - 90)
            x1 = s * 0.50 + math.cos(rad) * s * 0.06
            y1 = s * 0.50 + math.sin(rad) * s * 0.06
            x2 = s * 0.50 + math.cos(rad + 0.45) * s * 0.23
            y2 = s * 0.50 + math.sin(rad + 0.45) * s * 0.23
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    elif slug == "corsair":
        # Stylized triple sail triangles
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        for dx, top_y, scale in ((-0.16, 0.26, 0.9), (0.0, 0.20, 1.0), (0.16, 0.30, 0.82)):
            sail = QPainterPath()
            cx = s * (0.50 + dx)
            sail.moveTo(cx, s * top_y)
            sail.quadTo(cx + s * 0.13 * scale, s * 0.50, cx - s * 0.04, s * 0.72)
            sail.lineTo(cx - s * 0.10 * scale, s * 0.72)
            sail.closeSubpath()
            p.drawPath(sail)

    elif slug == "steelseries":
        # Concentric target circles + accent dot
        p.drawEllipse(QRectF(s * 0.23, s * 0.23, s * 0.54, s * 0.54))
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.11, s * 0.11)

    elif slug == "asus_rog":
        # Cyber eye crest
        eye = QPainterPath()
        eye.moveTo(s * 0.16, s * 0.58)
        eye.lineTo(s * 0.48, s * 0.28)
        eye.lineTo(s * 0.84, s * 0.44)
        eye.lineTo(s * 0.54, s * 0.72)
        eye.closeSubpath()
        p.drawPath(eye)

    elif slug == "microsoft":
        # Clean 4-square grid
        p.setPen(Qt.PenStyle.NoPen)
        colors = ("#F25022", "#7FBA00", "#00A4EF", "#FFB900")
        coords = ((0.24, 0.24), (0.52, 0.24), (0.24, 0.52), (0.52, 0.52))
        for col_hex, (rx, ry) in zip(colors, coords):
            p.setBrush(QBrush(QColor(col_hex)))
            p.drawRoundedRect(QRectF(s * rx, s * ry, s * 0.22, s * 0.22), s * 0.03, s * 0.03)

    elif slug == "sennheiser":
        # Split S wave crest
        p.drawRoundedRect(QRectF(s * 0.22, s * 0.24, s * 0.56, s * 0.52), s * 0.12, s * 0.12)
        p.drawLine(QPointF(s * 0.24, s * 0.50), QPointF(s * 0.76, s * 0.50))

    elif slug == "apple":
        # Minimalist apple silhouette
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(s * 0.27, s * 0.34, s * 0.46, s * 0.44))
        leaf = QPainterPath()
        leaf.moveTo(s * 0.50, s * 0.33)
        leaf.quadTo(s * 0.56, s * 0.18, s * 0.65, s * 0.20)
        leaf.quadTo(s * 0.60, s * 0.34, s * 0.50, s * 0.33)
        p.drawPath(leaf)

    elif slug == "huawei":
        # Petal fan
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        for ang in (-50, -25, 0, 25, 50):
            p.save()
            p.translate(s * 0.50, s * 0.70)
            p.rotate(ang)
            p.drawEllipse(QRectF(-s * 0.055, -s * 0.42, s * 0.11, s * 0.36))
            p.restore()

    elif slug == "generic":
        # Crisp wireless signal glyph
        p.drawArc(QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56), 35 * 16, 110 * 16)
        p.drawArc(QRectF(s * 0.34, s * 0.34, s * 0.32, s * 0.32), 35 * 16, 110 * 16)
        p.setBrush(QBrush(fg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(s * 0.50, s * 0.64), s * 0.075, s * 0.075)

    else:
        # Clean bold monogram text
        monograms = {
            "hyperx": "HX",
            "sony": "SONY",
            "vgn": "VGN",
            "atk": "ATK",
            "keychron": "K",
            "rapoo": "R",
            "bose": "BOSE",
            "jbl": "JBL",
            "edifier": "ED",
            "xiaomi": "MI",
            "samsung": "S",
            "wooting": "W",
            "dareu": "D",
            "akko": "AK",
            "pulsar": "P",
            "lamzu": "LZ",
        }
        txt = monograms.get(slug, slug[:2].upper())
        font_size = int(s * (0.25 if len(txt) >= 4 else (0.31 if len(txt) >= 2 else 0.44)))
        p.setFont(QFont("Segoe UI", font_size, QFont.Weight.Black))
        p.setPen(fg)
        p.drawText(QRectF(0, 0, s, s), Qt.AlignmentFlag.AlignCenter, txt)

    p.end()
    return pm


def generate_all_brand_logos(output_dir: Path, size: int = 128) -> list[Path]:
    """Generate PNG logo files for every supported brand slug."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for slug in BRAND_COLORS:
        out = output_dir / f"{slug}.png"
        pm = render_brand_logo_pixmap(slug, size=size)
        pm.save(str(out), "PNG")
        written.append(out)
    return written


def get_brand_logo_pixmap(brand: str, size: int = 32) -> QPixmap:
    """Load the brand PNG asset (with cached smooth scaling & vector fallback)."""
    slug = brand_to_slug(brand)
    key = (slug, size)
    cached = _PIXMAP_CACHE.get(key)
    if cached is not None and not cached.isNull():
        return cached

    path = resolve_asset_path(f"assets/brands/{slug}.png")
    if path is not None:
        raw = QPixmap(str(path))
        if not raw.isNull():
            scaled = raw.scaled(
                size,
                size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            return _cache_brand_pixmap(key, scaled)

    pm = render_brand_logo_pixmap(slug, size=size)
    return _cache_brand_pixmap(key, pm)


def render_product_illustration(
    category: DeviceCategory,
    size: int = 56,
    accent: Optional[QColor] = None,
    is_dark: bool = True,
) -> QPixmap:
    """Render detailed peripheral product silhouette with brand accent lighting."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    s = float(size)
    glow = accent or QColor("#38BDF8")
    shell_top = QColor("#334155") if is_dark else QColor("#E2E8F0")
    shell_bot = QColor("#1E293B") if is_dark else QColor("#CBD5E1")
    stroke = QColor("#94A3B8") if is_dark else QColor("#64748B")

    grad = QLinearGradient(0, s * 0.1, 0, s * 0.9)
    grad.setColorAt(0.0, shell_top)
    grad.setColorAt(1.0, shell_bot)

    if category == DeviceCategory.MOUSE:
        body = QRectF(s * 0.25, s * 0.10, s * 0.50, s * 0.80)
        p.setBrush(QBrush(grad))
        p.setPen(QPen(stroke, max(1.4, s * 0.03)))
        p.drawRoundedRect(body, s * 0.24, s * 0.24)
        # Button split & DPI accent line
        p.drawLine(QPointF(s * 0.26, s * 0.42), QPointF(s * 0.74, s * 0.42))
        p.drawLine(QPointF(s * 0.50, s * 0.10), QPointF(s * 0.50, s * 0.42))
        # Glowing scroll wheel
        p.setBrush(QBrush(glow))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(s * 0.455, s * 0.20, s * 0.09, s * 0.15), s * 0.04, s * 0.04)
        # Subtle logo arc on palm rest
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(glow, max(1.4, s * 0.032), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(s * 0.40, s * 0.56, s * 0.20, s * 0.18), 210 * 16, 120 * 16)

    elif category == DeviceCategory.HEADSET:
        # Headband
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(stroke, max(3.0, s * 0.075), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(s * 0.18, s * 0.14, s * 0.64, s * 0.62), 0 * 16, 180 * 16)
        # Ear cups
        p.setBrush(QBrush(grad))
        p.setPen(QPen(stroke, max(1.3, s * 0.028)))
        p.drawRoundedRect(QRectF(s * 0.12, s * 0.44, s * 0.18, s * 0.34), s * 0.08, s * 0.08)
        p.drawRoundedRect(QRectF(s * 0.70, s * 0.44, s * 0.18, s * 0.34), s * 0.08, s * 0.08)
        # RGB accent rings on earcups
        p.setBrush(QBrush(glow))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(s * 0.135, s * 0.51, s * 0.04, s * 0.20), s * 0.02, s * 0.02)
        p.drawRoundedRect(QRectF(s * 0.825, s * 0.51, s * 0.04, s * 0.20), s * 0.02, s * 0.02)
        # Boom mic
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(stroke, max(1.6, s * 0.038), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(s * 0.21, s * 0.78), QPointF(s * 0.44, s * 0.88))
        p.setBrush(QBrush(glow))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(s * 0.45, s * 0.88), s * 0.045, s * 0.045)

    elif category == DeviceCategory.KEYBOARD:
        board = QRectF(s * 0.06, s * 0.24, s * 0.88, s * 0.52)
        p.setBrush(QBrush(grad))
        p.setPen(QPen(stroke, max(1.4, s * 0.03)))
        p.drawRoundedRect(board, s * 0.09, s * 0.09)
        # Underglow strip
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(glow))
        p.drawRoundedRect(QRectF(s * 0.12, s * 0.72, s * 0.76, s * 0.035), s * 0.015, s * 0.015)
        # Keycaps
        key_fill = QColor("#475569") if is_dark else QColor("#FFFFFF")
        p.setBrush(QBrush(key_fill))
        for row, y in enumerate((0.33, 0.46, 0.59)):
            if row < 2:
                for col in range(6):
                    x = 0.13 + col * 0.128
                    p.drawRoundedRect(QRectF(s * x, s * y, s * 0.095, s * 0.085), s * 0.02, s * 0.02)
            else:
                p.drawRoundedRect(QRectF(s * 0.13, s * y, s * 0.11, s * 0.085), s * 0.02, s * 0.02)
                p.drawRoundedRect(QRectF(s * 0.27, s * y, s * 0.44, s * 0.085), s * 0.02, s * 0.02)
                p.drawRoundedRect(QRectF(s * 0.74, s * y, s * 0.11, s * 0.085), s * 0.02, s * 0.02)
        # Highlight Esc key
        p.setBrush(QBrush(glow))
        p.drawRoundedRect(QRectF(s * 0.13, s * 0.33, s * 0.095, s * 0.085), s * 0.02, s * 0.02)

    else:
        p.setBrush(QBrush(grad))
        p.setPen(QPen(stroke, max(1.5, s * 0.03)))
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.24, s * 0.64, s * 0.52), s * 0.12, s * 0.12)
        p.setBrush(QBrush(glow))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.12, s * 0.12)

    p.end()
    return pm


def get_device_visual_pixmap(
    device: DeviceInfo,
    size: int = 56,
    custom_icon_path: str = "",
    is_dark: bool = True,
) -> QPixmap:
    """Return composite product artwork (or user custom image) + brand PNG corner badge."""
    canvas = QPixmap(size, size)
    canvas.fill(Qt.GlobalColor.transparent)
    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    used_custom = False
    if custom_icon_path:
        custom_file = Path(custom_icon_path)
        if custom_file.exists():
            raw = QPixmap(str(custom_file))
            if not raw.isNull():
                scaled = raw.scaled(
                    size,
                    size,
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
                sx = max(0, (scaled.width() - size) // 2)
                sy = max(0, (scaled.height() - size) // 2)
                clip = QPainterPath()
                clip.addRoundedRect(QRectF(1, 1, size - 2, size - 2), size * 0.22, size * 0.22)
                p.setClipPath(clip)
                p.drawPixmap(0, 0, scaled, sx, sy, size, size)
                p.setClipping(False)
                used_custom = True

    if not used_custom:
        accent = get_brand_accent(device.brand)
        prod = render_product_illustration(device.category, size=size, accent=accent, is_dark=is_dark)
        p.drawPixmap(0, 0, prod)

    # Overlay crisp brand PNG badge on bottom-right corner
    badge_sz = max(18, int(size * 0.42))
    badge = get_brand_logo_pixmap(device.brand, size=badge_sz)
    bx = size - badge_sz
    by = size - badge_sz
    p.setBrush(QBrush(QColor("#0F172A" if is_dark else "#FFFFFF")))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(QRectF(bx - 1.5, by - 1.5, badge_sz + 3, badge_sz + 3), badge_sz * 0.26, badge_sz * 0.26)
    p.drawPixmap(bx, by, badge)

    p.end()
    return canvas


_ILLUSTRATION_RAW_CACHE: dict[str, QPixmap] = {}
_ILLUSTRATION_SCALED_CACHE: dict[tuple[str, int, int, float], QPixmap] = {}


def get_device_illustration_pixmap(
    device: DeviceInfo,
    width: int = 216,
    height: int = 168,
    custom_icon_path: str = "",
    dpr: float = 2.0,
) -> QPixmap:
    """Return high-DPI transparent 3D studio product illustration (or custom user image)."""
    scale = max(1.0, float(dpr))
    pw = max(1, int(round(width * scale)))
    ph = max(1, int(round(height * scale)))

    if custom_icon_path:
        cf = Path(custom_icon_path)
        if cf.exists():
            raw = QPixmap(str(cf))
            if not raw.isNull():
                sc = raw.scaled(
                    pw,
                    ph,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                sc.setDevicePixelRatio(scale)
                return sc

    cat_map = {
        DeviceCategory.MOUSE: "assets/device_mouse_v32.png",
        DeviceCategory.HEADSET: "assets/device_headset_v32.png",
        DeviceCategory.KEYBOARD: "assets/device_keyboard_v32.png",
    }
    rel = cat_map.get(device.category, "assets/device_mouse_v32.png")
    cache_key = (rel, int(width), int(height), scale)
    cached = _ILLUSTRATION_SCALED_CACHE.get(cache_key)
    if cached is not None and not cached.isNull():
        return cached

    raw = _ILLUSTRATION_RAW_CACHE.get(rel)
    if raw is None or raw.isNull():
        asset_file = resolve_asset_path(rel)
        if asset_file is not None and asset_file.exists():
            raw = QPixmap(str(asset_file))
            if not raw.isNull():
                _ILLUSTRATION_RAW_CACHE[rel] = raw

    if raw is not None and not raw.isNull():
        scaled = raw.scaled(
            pw,
            ph,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        scaled.setDevicePixelRatio(scale)
        if len(_ILLUSTRATION_SCALED_CACHE) >= 64:
            _ILLUSTRATION_SCALED_CACHE.pop(next(iter(_ILLUSTRATION_SCALED_CACHE)))
        _ILLUSTRATION_SCALED_CACHE[cache_key] = scaled
        return scaled

    # Graceful fallback to vector illustration
    fb = render_product_illustration(device.category, size=min(width, height), accent=get_brand_accent(device.brand), is_dark=False)
    return fb
