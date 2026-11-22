"""Win32 WM_DEVICECHANGE native event filter with debounce for instant USB/BT hotplug refresh."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from typing import Callable

from PyQt6.QtCore import QAbstractNativeEventFilter, QObject, QTimer

WM_DEVICECHANGE = 0x0219
DBT_DEVNODES_CHANGED = 0x0007
DBT_DEVICEARRIVAL = 0x8000
DBT_DEVICEREMOVECOMPLETE = 0x8004


class WinDeviceChangeFilter(QAbstractNativeEventFilter):
    """Listens to Windows WM_DEVICECHANGE events and triggers a debounced scan."""

    def __init__(self, on_change: Callable[[], None], debounce_ms: int = 1200) -> None:
        super().__init__()
        self._debounce = QTimer()
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(debounce_ms)
        self._debounce.timeout.connect(on_change)

    def nativeEventFilter(self, eventType, message):
        try:
            if bytes(eventType) == b"windows_generic_MSG" and message is not None:
                msg = ctypes.cast(int(message), ctypes.POINTER(wt.MSG)).contents
                if msg.message == WM_DEVICECHANGE and msg.wParam in (
                    DBT_DEVICEARRIVAL,
                    DBT_DEVICEREMOVECOMPLETE,
                    DBT_DEVNODES_CHANGED,
                ):
                    self._debounce.start()
        except Exception:
            pass
        return False, 0
