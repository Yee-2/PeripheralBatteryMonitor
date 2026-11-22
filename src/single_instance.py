"""Single-instance lock (Win32 Mutex) and IPC wake-up server via QLocalServer."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from typing import Optional

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

MUTEX_NAME = "Local\\PeripheralBatteryMonitor_Mutex"
IPC_SERVER_NAME = "PeripheralBatteryMonitor_IPC"
ERROR_ALREADY_EXISTS = 183

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
_kernel32.CreateMutexW.restype = ctypes.c_void_p
_kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
_kernel32.CloseHandle.restype = wt.BOOL


class SingleInstanceGuard(QObject):
    """Ensures only one GUI instance runs and forwards SHOW commands to it."""

    show_requested = pyqtSignal()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._mutex_handle: Optional[int] = None
        self._server: Optional[QLocalServer] = None
        self.is_primary = False

    def acquire(self) -> bool:
        handle = _kernel32.CreateMutexW(None, False, MUTEX_NAME)
        last_err = ctypes.get_last_error()
        if handle and last_err == ERROR_ALREADY_EXISTS:
            _kernel32.CloseHandle(handle)
            self._notify_existing()
            self.is_primary = False
            return False

        self._mutex_handle = handle
        self.is_primary = True

        # Clean up any leftover socket from an unclean crash
        QLocalServer.removeServer(IPC_SERVER_NAME)
        server = QLocalServer(self)
        server.newConnection.connect(self._on_new_connection)
        if server.listen(IPC_SERVER_NAME):
            self._server = server
        return True

    def _notify_existing(self) -> None:
        socket = QLocalSocket()
        socket.connectToServer(IPC_SERVER_NAME)
        if socket.waitForConnected(800):
            socket.write(b"SHOW\n")
            socket.flush()
            socket.waitForBytesWritten(500)
            socket.disconnectFromServer()

    def _on_new_connection(self) -> None:
        if not self._server:
            return
        while self._server.hasPendingConnections():
            client = self._server.nextPendingConnection()
            if client is None:
                continue
            if client.waitForReadyRead(300):
                payload = bytes(client.readAll()).decode("utf-8", errors="ignore").strip()
                if "SHOW" in payload:
                    self.show_requested.emit()
            client.close()
            client.deleteLater()

    def release(self) -> None:
        if self._server:
            self._server.close()
            self._server = None
        if self._mutex_handle:
            _kernel32.CloseHandle(self._mutex_handle)
            self._mutex_handle = None
