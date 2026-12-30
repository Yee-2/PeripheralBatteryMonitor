"""Unified USB / 2.4GHz / Wired HID battery and peripheral discovery backend."""

from __future__ import annotations

import ctypes
import re
from datetime import datetime
from typing import Optional

from src.backends.base import BatteryBackend, HidProtocolHandler, PhysicalHidGroup
from src.backends.bt_pnp import (
    DEVPKEY_DEVICE_CLASS,
    DEVPKEY_DEVICE_FRIENDLY_NAME,
    _read_str_prop,
    _setupapi,
    DIGCF_ALLCLASSES,
    DIGCF_PRESENT,
)
from src.backends.hid_transport import (
    SP_DEVINFO_DATA,
    _is_valid_handle,
    device_io_guard,
    enumerate_hid_devices,
    group_hid_nodes,
)
from src.backends.protocols.asus_rog import AsusRogHidProtocol
from src.backends.protocols.compx import CompxHidProtocol
from src.backends.protocols.corsair import (
    CORSAIR_BRAGI_WIRELESS_PIDS,
    CORSAIR_V2_WIRELESS_PIDS,
    CORSAIR_VID,
    CORSAIR_VOID_PIDS,
    CorsairHidProtocol,
)
from src.backends.protocols.hyperx import (
    CLOUD_2_WIRELESS_PIDS,
    CLOUD_ALPHA_WIRELESS_PIDS,
    CLOUD_FLIGHT_PIDS,
    HYPERX_HP_VID,
    HYPERX_KINGSTON_VID,
    HyperxHidProtocol,
)
from src.backends.protocols.logitech import LOGITECH_VID, LogitechHidppProtocol
from src.backends.protocols.mchose import MCHOSE_HEADSET_IDS, MchoseHeadsetProtocol
from src.backends.protocols.razer import RAZER_DONGLE_PIDS, RAZER_VID, RazerHidProtocol
from src.backends.protocols.sony import PULSE_3D_PID, SONY_VID, SonyHidProtocol
from src.backends.protocols.standard_hid import StandardHidBatteryProtocol
from src.backends.protocols.steelseries import (
    ARCTIS_1_PIDS,
    ARCTIS_7_PIDS,
    ARCTIS_7_PLUS_PIDS,
    ARCTIS_9_PIDS,
    ARCTIS_NOVA_7_DISCRETE_PIDS,
    ARCTIS_NOVA_7_PCT_PIDS,
    ARCTIS_NOVA_PRO_PIDS,
    STEELSERIES_VID,
    SteelSeriesHidProtocol,
)
from src.brands import classify_device, detect_brand
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo

_USB_VID_PID_RE = re.compile(r"USB\\VID_([0-9A-Fa-f]{4})&PID_([0-9A-Fa-f]{4})", re.IGNORECASE)

# Internal / non-peripheral VIDs and keywords to ignore in wired fallback
_IGNORED_VIDS: set[int] = {
    0x0000,
    0x8086,  # Intel HID Event Filter / internal
    0x8087,  # Intel Bluetooth adapter
    0x048D,  # ITE Motherboard RGB controller
    0x0BDA,  # Realtek USB hub / card reader
    0x05E3,  # Genesys USB hub
    0x1022,  # AMD
    0x04F3,  # ELAN internal touchpad/touchscreen
    0x06CB,  # Synaptics internal touchpad
    0x27C6,  # Goodix fingerprint
    0x13D3,  # IMC Networks
    0x2BDF,  # Generic 1080P USB Camera
}

_IGNORED_NAME_KEYWORDS = (
    "camera",
    "webcam",
    "touchscreen",
    "touch screen",
    "fingerprint",
    "rgb controller",
    "ite device",
    "hid event filter",
    "converteddevice",
    "intc816",
    "usb hub",
)

# Virtual driver-emulated VID/PIDs (e.g. Logitech G HUB Virtual Keyboard/Mouse)
_IGNORED_VID_PIDS: set[tuple[int, int]] = {
    (0x046D, 0xC231),
    (0x046D, 0xC232),
    (0x046D, 0xC233),
}

# Dedicated 2.4GHz wireless dongle VID/PIDs that must not fall back to fake "Wired" when powered off
_WIRELESS_DONGLE_VID_PIDS: set[tuple[int, int]] = (
    set(MCHOSE_HEADSET_IDS)
    | {(RAZER_VID, pid) for pid in RAZER_DONGLE_PIDS}
    | {(CORSAIR_VID, pid) for pid in (CORSAIR_VOID_PIDS | CORSAIR_BRAGI_WIRELESS_PIDS | CORSAIR_V2_WIRELESS_PIDS)}
    | {(HYPERX_KINGSTON_VID, pid) for pid in (CLOUD_FLIGHT_PIDS | CLOUD_2_WIRELESS_PIDS)}
    | {(HYPERX_HP_VID, pid) for pid in (CLOUD_2_WIRELESS_PIDS | CLOUD_ALPHA_WIRELESS_PIDS)}
    | {(SONY_VID, PULSE_3D_PID)}
    | {
        (STEELSERIES_VID, pid)
        for pid in (
            ARCTIS_1_PIDS
            | ARCTIS_7_PIDS
            | ARCTIS_7_PLUS_PIDS
            | ARCTIS_9_PIDS
            | ARCTIS_NOVA_7_DISCRETE_PIDS
            | ARCTIS_NOVA_7_PCT_PIDS
            | ARCTIS_NOVA_PRO_PIDS
        )
    }
)


def _scan_usb_audio_vid_pids() -> dict[tuple[int, int], str]:
    """Find present USB audio (MEDIA) endpoints so wired USB headsets are recognized."""
    found: dict[tuple[int, int], str] = {}
    hdev = _setupapi.SetupDiGetClassDevsW(
        None, "USB", None, DIGCF_ALLCLASSES | DIGCF_PRESENT
    )
    if not _is_valid_handle(hdev):
        return found
    try:
        idx = 0
        while True:
            dev_info = SP_DEVINFO_DATA()
            dev_info.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)
            if not _setupapi.SetupDiEnumDeviceInfo(hdev, idx, ctypes.byref(dev_info)):
                break
            idx += 1

            id_buf = ctypes.create_unicode_buffer(512)
            if not _setupapi.SetupDiGetDeviceInstanceIdW(
                hdev, ctypes.byref(dev_info), id_buf, 512, None
            ):
                continue
            inst_id = id_buf.value
            m = _USB_VID_PID_RE.search(inst_id)
            if not m:
                continue
            vid = int(m.group(1), 16)
            pid = int(m.group(2), 16)
            if vid in _IGNORED_VIDS:
                continue

            cls_name = _read_str_prop(hdev, dev_info, DEVPKEY_DEVICE_CLASS)
            if cls_name.upper() != "MEDIA":
                continue

            fname = _read_str_prop(hdev, dev_info, DEVPKEY_DEVICE_FRIENDLY_NAME)
            if any(k in fname.lower() for k in ("camera", "webcam")):
                continue
            found[(vid, pid)] = fname
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(hdev)
    return found


def _is_peripheral_fallback_group(
    group: PhysicalHidGroup, audio_vid_pids: dict[tuple[int, int], str]
) -> tuple[bool, bool]:
    """Return (should_emit_wired_fallback, has_audio)."""
    if group.is_bluetooth:
        return False, False
    if group.vid in _IGNORED_VIDS or (group.vid, group.pid) in _IGNORED_VID_PIDS:
        return False, False
    if (group.vid, group.pid) in _WIRELESS_DONGLE_VID_PIDS:
        return False, False
    if group.vid == LOGITECH_VID and (group.pid & 0xFF00) == 0xC500:
        return False, False
    key_up = group.container_key.upper()
    if any(tok in key_up for tok in ("INTC", "ACPI\\", "CONVERTEDDEVICE", "BTH")):
        return False, False

    name_low = f"{group.manufacturer} {group.product}".lower()
    if any(k in name_low for k in _IGNORED_NAME_KEYWORDS):
        return False, False

    has_audio = (group.vid, group.pid) in audio_vid_pids
    usages = {(n.usage_page, n.usage) for n in group.nodes}
    has_kbd_or_mouse = (0x0001, 0x0006) in usages or (0x0001, 0x0002) in usages

    # Exclude generic receiver dongles that didn't respond (sleeping mouse/headset)
    # unless explicitly wired
    if any(tok in name_low for tok in ("receiver", "dongle", "nano transceiver", "2.4g adapter", "接收器")):
        return False, False

    return (has_kbd_or_mouse or has_audio), has_audio


class UsbHidBackend(BatteryBackend):
    """Scans all USB / 2.4GHz / Wired HID peripherals using brand & standard protocols."""

    name = "usb_hid"

    def __init__(self) -> None:
        self.handlers: list[HidProtocolHandler] = sorted(
            [
                LogitechHidppProtocol(),
                MchoseHeadsetProtocol(),
                RazerHidProtocol(),
                SteelSeriesHidProtocol(),
                CorsairHidProtocol(),
                HyperxHidProtocol(),
                CompxHidProtocol(),
                AsusRogHidProtocol(),
                SonyHidProtocol(),
                StandardHidBatteryProtocol(),
            ],
            key=lambda h: h.priority,
        )
        self.last_diagnostics: list[dict] = []
        self.last_present_containers: set[str] = set()

    def scan(self) -> list[DeviceInfo]:
        nodes = enumerate_hid_devices()
        groups = group_hid_nodes(nodes)
        self.last_present_containers = {g.container_key for g in groups}
        audio_vid_pids = _scan_usb_audio_vid_pids()

        results: list[DeviceInfo] = []
        matched_keys: set[str] = set()
        diag_list: list[dict] = []
        now = datetime.now()

        for group in groups:
            group_diag = {
                "container_key": group.container_key,
                "vid": f"0x{group.vid:04X}",
                "pid": f"0x{group.pid:04X}",
                "manufacturer": group.manufacturer,
                "product": group.product,
                "is_bluetooth": group.is_bluetooth,
                "collections": [
                    {
                        "usage_page": f"0x{n.usage_page:04X}",
                        "usage": f"0x{n.usage:04X}",
                        "in": n.in_len,
                        "out": n.out_len,
                        "feat": n.feat_len,
                        "if": n.interface_num,
                    }
                    for n in group.nodes
                ],
                "matched_protocol": None,
                "devices_found": 0,
            }

            matched_devices: list[DeviceInfo] = []
            with device_io_guard(group.container_key):
                for handler in self.handlers:
                    try:
                        if not handler.can_handle(group):
                            continue
                        devs = handler.query(group)
                        if devs:
                            matched_devices.extend(devs)
                            group_diag["matched_protocol"] = handler.name
                            group_diag["devices_found"] = len(devs)
                            break
                    except Exception as exc:
                        group_diag.setdefault("errors", []).append(f"{handler.name}: {exc}")

            if matched_devices:
                matched_keys.add(group.container_key)
                for dev in matched_devices:
                    dev.extra.setdefault("container_key", group.container_key)
                results.extend(matched_devices)
                diag_list.append(group_diag)
                continue

            # Wired peripheral fallback (keyboards/mice/USB headsets without battery telemetry)
            should_emit, has_audio = _is_peripheral_fallback_group(group, audio_vid_pids)
            if should_emit:
                raw_name = group.best_name(audio_vid_pids.get((group.vid, group.pid), ""))
                brand = detect_brand(
                    vid=group.vid,
                    manufacturer=group.manufacturer,
                    product_name=raw_name,
                )
                category = classify_device(
                    name=raw_name,
                    hid_usages=group.all_usages(),
                    has_audio=has_audio,
                )
                if category != DeviceCategory.OTHER:
                    group_diag["matched_protocol"] = "USB Wired Fallback"
                    group_diag["devices_found"] = 1
                    results.append(
                        DeviceInfo(
                            device_id=f"usb:{group.container_key}",
                            name=raw_name,
                            brand=brand,
                            category=category,
                            connection=ConnectionType.WIRED,
                            battery_percent=None,
                            status=BatteryStatus.WIRED_POWER,
                            protocol="USB 有线直连",
                            vid=group.vid,
                            pid=group.pid,
                            is_online=True,
                            last_updated=now,
                            extra={"supports_battery": False},
                        )
                    )

            diag_list.append(group_diag)

        self.last_diagnostics = diag_list
        return results
