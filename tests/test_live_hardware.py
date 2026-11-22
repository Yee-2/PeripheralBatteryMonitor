"""Live hardware integration smoke test against physically connected peripherals."""

from __future__ import annotations

from src.config import AppConfig
from src.core.monitor import DeviceMonitorWorker
from src.models import BatteryStatus, ConnectionType, DeviceCategory


def test_live_hardware_scan_runs_cleanly() -> None:
    worker = DeviceMonitorWorker(AppConfig())
    devices = worker.scan_once_sync()
    assert isinstance(devices, list)

    for d in devices:
        assert d.device_id
        assert d.name
        if d.battery_percent is not None:
            assert 0 <= d.battery_percent <= 100

    by_vid_pid = {(d.vid, d.pid): d for d in devices}

    # MCHOSE Jet75-II wired keyboard (if connected)
    if (0x41E4, 0x211A) in by_vid_pid:
        kbd = by_vid_pid[(0x41E4, 0x211A)]
        assert kbd.category == DeviceCategory.KEYBOARD
        assert kbd.connection == ConnectionType.WIRED
        assert kbd.status == BatteryStatus.WIRED_POWER

    # MCHOSE V9 PRO wireless headset (if connected & powered on)
    if (0x291D, 0x385D) in by_vid_pid:
        hs = by_vid_pid[(0x291D, 0x385D)]
        assert hs.category == DeviceCategory.HEADSET
        assert hs.connection == ConnectionType.WIRELESS_24G
        assert hs.battery_percent is not None and 0 <= hs.battery_percent <= 100

    # Logitech PRO X Wireless mouse (if awake during test)
    if (0x046D, 0xC547) in by_vid_pid:
        mouse = by_vid_pid[(0x046D, 0xC547)]
        assert mouse.category == DeviceCategory.MOUSE
        assert mouse.connection == ConnectionType.WIRELESS_24G
        assert mouse.battery_percent is not None and 0 <= mouse.battery_percent <= 100
