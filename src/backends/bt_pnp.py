"""Windows native Bluetooth PnP battery backend (Classic HFP / paired BLE HID)."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from src.backends.base import BatteryBackend
from src.backends.hid_transport import GUID, SP_DEVINFO_DATA, _is_valid_handle
from src.brands import classify_device, detect_brand
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo

DIGCF_PRESENT = 0x00000002
DIGCF_ALLCLASSES = 0x00000004

DEVPROP_TYPE_BYTE = 0x00000003
DEVPROP_TYPE_UINT32 = 0x00000007
DEVPROP_TYPE_UINT64 = 0x00000009
DEVPROP_TYPE_BOOLEAN = 0x00000011
DEVPROP_TYPE_STRING = 0x00000012


class DEVPROPKEY(ctypes.Structure):
    _fields_ = [
        ("fmtid", GUID),
        ("pid", wt.ULONG),
    ]


def _make_guid(d1: int, d2: int, d3: int, d4_hex: str) -> GUID:
    raw = bytes.fromhex(d4_hex.replace("-", ""))
    arr = (ctypes.c_ubyte * 8)(*raw)
    return GUID(d1, d2, d3, arr)


DEVPKEY_BLUETOOTH_BATTERY = DEVPROPKEY(
    _make_guid(0x104EA319, 0x6EE2, 0x4701, "BD478DDBF425BBE5"), 2
)
DEVPKEY_DEVICE_IS_CONNECTED = DEVPROPKEY(
    _make_guid(0x83DA6326, 0x97A6, 0x4088, "9453A1923F573B29"), 15
)
DEVPKEY_DEVICE_FRIENDLY_NAME = DEVPROPKEY(
    _make_guid(0xA45C254E, 0xDF1C, 0x4EFD, "802067D146A850E0"), 14
)
DEVPKEY_DEVICE_DESC = DEVPROPKEY(
    _make_guid(0xA45C254E, 0xDF1C, 0x4EFD, "802067D146A850E0"), 2
)
DEVPKEY_DEVICE_MANUFACTURER = DEVPROPKEY(
    _make_guid(0xA45C254E, 0xDF1C, 0x4EFD, "802067D146A850E0"), 13
)
DEVPKEY_DEVICE_CLASS = DEVPROPKEY(
    _make_guid(0xA45C254E, 0xDF1C, 0x4EFD, "802067D146A850E0"), 9
)
DEVPKEY_BLUETOOTH_ADDRESS = DEVPROPKEY(
    _make_guid(0x2BD67D8B, 0x8BEB, 0x48D5, "87E06CDA3428040A"), 1
)
DEVPKEY_BLUETOOTH_COD = DEVPROPKEY(
    _make_guid(0x2BD67D8B, 0x8BEB, 0x48D5, "87E06CDA3428040A"), 10
)

_setupapi = ctypes.WinDLL("setupapi", use_last_error=True)

_setupapi.SetupDiGetClassDevsW.argtypes = [
    ctypes.POINTER(GUID),
    wt.LPCWSTR,
    ctypes.c_void_p,
    wt.DWORD,
]
_setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p

_setupapi.SetupDiEnumDeviceInfo.argtypes = [
    ctypes.c_void_p,
    wt.DWORD,
    ctypes.POINTER(SP_DEVINFO_DATA),
]
_setupapi.SetupDiEnumDeviceInfo.restype = wt.BOOL

_setupapi.SetupDiGetDeviceInstanceIdW.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(SP_DEVINFO_DATA),
    wt.LPWSTR,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
]
_setupapi.SetupDiGetDeviceInstanceIdW.restype = wt.BOOL

_setupapi.SetupDiGetDevicePropertyW.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(SP_DEVINFO_DATA),
    ctypes.POINTER(DEVPROPKEY),
    ctypes.POINTER(wt.ULONG),
    ctypes.c_void_p,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
    wt.DWORD,
]
_setupapi.SetupDiGetDevicePropertyW.restype = wt.BOOL

_setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
_setupapi.SetupDiDestroyDeviceInfoList.restype = wt.BOOL

_MAC_DEV_RE = re.compile(r"(?:DEV_|&|_)([0-9A-Fa-f]{12})(?:_|\\|$|&)")
_VID_PID_RE = re.compile(r"VID(?:_|&02)([0-9A-Fa-f]{4}).*?PID(?:_|&)([0-9A-Fa-f]{4})", re.IGNORECASE)
_NOISE_SUFFIX_RE = re.compile(
    r"\s*(?:-|—)?\s*(?:Hands-Free\s*AG\s*Audio|Hands-Free\s*HF\s*Audio|Hands-Free|"
    r"Avrcp\s*Transport|Stereo|A2DP\s*SNK|免提\s*AG\s*音频|免提|立体声)\s*$",
    re.IGNORECASE,
)


@dataclass
class BtPnpRecord:
    """Raw PnP device property record for a Bluetooth-related Windows device node."""

    instance_id: str
    friendly_name: str = ""
    device_desc: str = ""
    manufacturer: str = ""
    device_class: str = ""
    is_connected: Optional[bool] = None
    battery_percent: Optional[int] = None
    bt_address: str = ""
    bt_cod: Optional[int] = None


def normalize_bt_mac(raw: str) -> Optional[str]:
    if not raw:
        return None
    hex_chars = "".join(ch for ch in raw.upper() if ch in "0123456789ABCDEF")
    if len(hex_chars) == 12:
        return hex_chars
    return None


def extract_bt_mac(instance_id: str, prop_addr: str = "") -> Optional[str]:
    mac = normalize_bt_mac(prop_addr)
    if mac:
        return mac
    m = _MAC_DEV_RE.search(instance_id or "")
    if m:
        return m.group(1).upper()
    return None


def clean_bt_device_name(name: str) -> str:
    cleaned = (name or "").strip()
    for _ in range(2):
        cleaned = _NOISE_SUFFIX_RE.sub("", cleaned).strip()
    return cleaned


def _read_devprop_bytes(
    hdev: int, dev_info: SP_DEVINFO_DATA, key: DEVPROPKEY
) -> tuple[Optional[int], Optional[bytes]]:
    ptype = wt.ULONG(0)
    req = wt.DWORD(0)
    _setupapi.SetupDiGetDevicePropertyW(
        hdev,
        ctypes.byref(dev_info),
        ctypes.byref(key),
        ctypes.byref(ptype),
        None,
        0,
        ctypes.byref(req),
        0,
    )
    if req.value == 0:
        return None, None
    buf = ctypes.create_string_buffer(req.value)
    if not _setupapi.SetupDiGetDevicePropertyW(
        hdev,
        ctypes.byref(dev_info),
        ctypes.byref(key),
        ctypes.byref(ptype),
        buf,
        req.value,
        None,
        0,
    ):
        return None, None
    return int(ptype.value), bytes(buf.raw[: req.value])


def _read_str_prop(hdev: int, dev_info: SP_DEVINFO_DATA, key: DEVPROPKEY) -> str:
    ptype, raw = _read_devprop_bytes(hdev, dev_info, key)
    if ptype == DEVPROP_TYPE_STRING and raw:
        return raw.decode("utf-16-le", errors="ignore").rstrip("\x00").strip()
    return ""


def _read_bool_prop(hdev: int, dev_info: SP_DEVINFO_DATA, key: DEVPROPKEY) -> Optional[bool]:
    ptype, raw = _read_devprop_bytes(hdev, dev_info, key)
    if ptype == DEVPROP_TYPE_BOOLEAN and raw:
        return raw[0] != 0
    return None


def _read_int_prop(hdev: int, dev_info: SP_DEVINFO_DATA, key: DEVPROPKEY) -> Optional[int]:
    ptype, raw = _read_devprop_bytes(hdev, dev_info, key)
    if not raw:
        return None
    if ptype == DEVPROP_TYPE_BYTE:
        return raw[0]
    if ptype == DEVPROP_TYPE_UINT32 and len(raw) >= 4:
        return int.from_bytes(raw[:4], "little")
    if ptype == DEVPROP_TYPE_UINT64 and len(raw) >= 8:
        return int.from_bytes(raw[:8], "little")
    return None


def merge_bt_pnp_records(records: list[BtPnpRecord]) -> list[DeviceInfo]:
    """Merge raw Windows PnP Bluetooth records by MAC address into DeviceInfo objects."""
    by_mac: dict[str, list[BtPnpRecord]] = defaultdict(list)
    for rec in records:
        mac = extract_bt_mac(rec.instance_id, rec.bt_address)
        if not mac:
            continue
        by_mac[mac].append(rec)

    devices: list[DeviceInfo] = []
    now = datetime.now()

    for mac, group in by_mac.items():
        batteries = [
            r.battery_percent
            for r in group
            if r.battery_percent is not None and 0 <= r.battery_percent <= 100
        ]
        if not batteries:
            continue

        conn_flags = [r.is_connected for r in group if r.is_connected is not None]
        if conn_flags and not any(conn_flags):
            continue

        # Prefer battery from connected nodes if mixed
        conn_batteries = [
            r.battery_percent
            for r in group
            if r.battery_percent is not None and 0 <= r.battery_percent <= 100 and r.is_connected is not False
        ]
        battery = conn_batteries[0] if conn_batteries else batteries[0]

        # Select cleanest device name (avoid generic HID/Hands-Free names)
        candidate_names: list[tuple[int, str]] = []
        has_audio = False
        bt_cod: Optional[int] = None
        manufacturer = ""
        vid: Optional[int] = None
        pid: Optional[int] = None

        for r in group:
            if r.bt_cod and not bt_cod:
                bt_cod = r.bt_cod
            if r.manufacturer and not manufacturer:
                manufacturer = r.manufacturer
            if not vid:
                m = _VID_PID_RE.search(r.instance_id)
                if m:
                    vid = int(m.group(1), 16)
                    pid = int(m.group(2), 16)

            cls_low = r.device_class.lower()
            inst_up = r.instance_id.upper()
            raw_name = (r.friendly_name or r.device_desc or "").strip()
            low_name = raw_name.lower()

            if (
                cls_low in ("audioendpoint", "media")
                or "hands-free" in low_name
                or "avrcp" in low_name
                or "stereo" in low_name
                or "0000111E" in inst_up
                or "0000110B" in inst_up
                or "0000110E" in inst_up
            ):
                has_audio = True

            cleaned = clean_bt_device_name(raw_name)
            if not cleaned:
                continue
            low_clean = cleaned.lower()
            if any(
                g in low_clean
                for g in (
                    "hid-compliant",
                    "hid keyboard",
                    "hid mouse",
                    "符合 hid",
                    "bluetooth device",
                    "microsoft bluetooth",
                    "avrcp",
                    "hands-free",
                )
            ):
                continue

            score = 0
            if "BTHENUM\\DEV_" in inst_up or "BTHLE\\DEV_" in inst_up:
                score += 20
            if not _NOISE_SUFFIX_RE.search(raw_name):
                score += 10
            score += min(len(cleaned), 40) // 10
            candidate_names.append((score, cleaned))

        candidate_names.sort(key=lambda item: item[0], reverse=True)
        name = candidate_names[0][1] if candidate_names else f"Bluetooth Device ({mac[-4:]})"

        # Determine HID usages if present on any child
        hid_usages: list[tuple[Optional[int], int, int]] = []
        for r in group:
            cls_low = r.device_class.lower()
            if cls_low == "mouse":
                hid_usages.append((0, 0x0001, 0x0002))
            elif cls_low == "keyboard":
                hid_usages.append((0, 0x0001, 0x0006))

        brand = detect_brand(vid=vid, manufacturer=manufacturer, product_name=name)
        category = classify_device(
            name=name,
            bt_cod=bt_cod,
            hid_usages=hid_usages or None,
            has_audio=has_audio,
        )

        # Skip unrelated phones/hosts if classified as OTHER and looks like phone/PC
        if category == DeviceCategory.OTHER and bt_cod:
            major = (bt_cod >> 8) & 0x1F
            if major in (0x01, 0x02):  # Computer / Phone
                continue

        formatted_mac = ":".join(mac[i : i + 2] for i in range(0, 12, 2))
        status = BatteryStatus.FULL if battery == 100 else BatteryStatus.DISCHARGING
        devices.append(
            DeviceInfo(
                device_id=f"bt:{mac}",
                name=name,
                brand=brand,
                category=category,
                connection=ConnectionType.BLUETOOTH,
                battery_percent=battery,
                status=status,
                protocol="Windows 蓝牙 PnP",
                vid=vid,
                pid=pid,
                bt_address=formatted_mac,
                is_online=True,
                last_updated=now,
                extra={"bt_cod": f"0x{bt_cod:06X}" if bt_cod else None},
            )
        )

    return devices


class BluetoothPnpBackend(BatteryBackend):
    """Queries Windows SetupAPI PnP Bluetooth nodes for battery levels."""

    name = "bluetooth_pnp"

    def collect_raw_records(self) -> list[BtPnpRecord]:
        hdev = _setupapi.SetupDiGetClassDevsW(
            None, None, None, DIGCF_ALLCLASSES | DIGCF_PRESENT
        )
        if not _is_valid_handle(hdev):
            return []

        records: list[BtPnpRecord] = []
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
                upper = inst_id.upper()

                if not (
                    upper.startswith("BTHENUM\\")
                    or upper.startswith("BTHLE\\")
                    or upper.startswith("BTHLEDEVICE\\")
                    or (upper.startswith("HID\\") and ("BTH" in upper or "{00001812" in upper))
                ):
                    continue

                battery = _read_int_prop(hdev, dev_info, DEVPKEY_BLUETOOTH_BATTERY)
                is_conn = _read_bool_prop(hdev, dev_info, DEVPKEY_DEVICE_IS_CONNECTED)
                fname = _read_str_prop(hdev, dev_info, DEVPKEY_DEVICE_FRIENDLY_NAME)
                desc = _read_str_prop(hdev, dev_info, DEVPKEY_DEVICE_DESC)
                mfr = _read_str_prop(hdev, dev_info, DEVPKEY_DEVICE_MANUFACTURER)
                dcls = _read_str_prop(hdev, dev_info, DEVPKEY_DEVICE_CLASS)
                baddr = _read_str_prop(hdev, dev_info, DEVPKEY_BLUETOOTH_ADDRESS)
                cod = _read_int_prop(hdev, dev_info, DEVPKEY_BLUETOOTH_COD)

                records.append(
                    BtPnpRecord(
                        instance_id=inst_id,
                        friendly_name=fname,
                        device_desc=desc,
                        manufacturer=mfr,
                        device_class=dcls,
                        is_connected=is_conn,
                        battery_percent=battery,
                        bt_address=baddr,
                        bt_cod=cod,
                    )
                )
        finally:
            _setupapi.SetupDiDestroyDeviceInfoList(hdev)

        return records

    def scan(self) -> list[DeviceInfo]:
        try:
            records = self.collect_raw_records()
            return merge_bt_pnp_records(records)
        except Exception:
            return []
