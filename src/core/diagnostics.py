"""Diagnostics sanitization helpers masking MAC addresses, serials, and personal paths."""

from __future__ import annotations

import re
from typing import Any

_MAC_COLON_RE = re.compile(r"\b([0-9A-Fa-f]{2}):([0-9A-Fa-f]{2}):([0-9A-Fa-f]{2}):([0-9A-Fa-f]{2}):([0-9A-Fa-f]{2}):([0-9A-Fa-f]{2})\b")
_MAC_12_RE = re.compile(r"(DEV_|BT:)([0-9A-Fa-f]{4})([0-9A-Fa-f]{4})([0-9A-Fa-f]{4})", re.IGNORECASE)
_SENSITIVE_KEYS = {"serial", "serial_number", "user_path", "home"}


def mask_mac(mac: str) -> str:
    """Mask middle bytes of a MAC address while keeping OUI prefix and suffix."""
    if not mac:
        return mac
    m = _MAC_COLON_RE.search(mac)
    if m:
        return f"{m.group(1)}:{m.group(2)}:**:**:{m.group(5)}:{m.group(6)}"
    cleaned = "".join(ch for ch in mac.upper() if ch in "0123456789ABCDEF")
    if len(cleaned) == 12:
        return f"{cleaned[:4]}****{cleaned[-4:]}"
    return "****"


def _sanitize_string(val: str) -> str:
    val = _MAC_COLON_RE.sub(r"\1:\2:**:**:\5:\6", val)
    val = _MAC_12_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}****{m.group(4)}", val)
    return val


def sanitize_diagnostics(obj: Any) -> Any:
    """Recursively mask MAC addresses, serial numbers, and sensitive strings."""
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in _SENSITIVE_KEYS and isinstance(v, str) and v:
                out[k] = "***REDACTED***"
            elif kl in ("bt_address", "mac", "address") and isinstance(v, str) and v:
                out[k] = mask_mac(v)
            else:
                out[k] = sanitize_diagnostics(v)
        return out
    if isinstance(obj, list):
        return [sanitize_diagnostics(item) for item in obj]
    if isinstance(obj, str):
        return _sanitize_string(obj)
    return obj
