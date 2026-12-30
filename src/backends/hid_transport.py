"""Pure Win32 HID enumeration and overlapped I/O transport via ctypes."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import re
import threading
import time
from collections import defaultdict
from contextlib import contextmanager
from typing import Callable, Iterator, Optional

from src.backends.base import PhysicalHidGroup
from src.models import HidDeviceNode, HidValueCapInfo

DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
FILE_FLAG_OVERLAPPED = 0x40000000

WAIT_OBJECT_0 = 0x00000000
ERROR_IO_PENDING = 997

HIDP_STATUS_SUCCESS = 0x00110000

INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
IS_64BIT = ctypes.sizeof(ctypes.c_void_p) == 8

_MI_RE = re.compile(r"mi_([0-9a-fA-F]{2})", re.IGNORECASE)


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wt.DWORD),
        ("Data2", wt.WORD),
        ("Data3", wt.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wt.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("ClassGuid", GUID),
        ("DevInst", wt.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Size", wt.DWORD),
        ("VendorID", wt.USHORT),
        ("ProductID", wt.USHORT),
        ("VersionNumber", wt.USHORT),
    ]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", wt.USHORT),
        ("UsagePage", wt.USHORT),
        ("InputReportByteLength", wt.USHORT),
        ("OutputReportByteLength", wt.USHORT),
        ("FeatureReportByteLength", wt.USHORT),
        ("Reserved", wt.USHORT * 17),
        ("NumberLinkCollectionNodes", wt.USHORT),
        ("NumberInputButtonCaps", wt.USHORT),
        ("NumberInputValueCaps", wt.USHORT),
        ("NumberInputDataIndices", wt.USHORT),
        ("NumberOutputButtonCaps", wt.USHORT),
        ("NumberOutputValueCaps", wt.USHORT),
        ("NumberOutputDataIndices", wt.USHORT),
        ("NumberFeatureButtonCaps", wt.USHORT),
        ("NumberFeatureValueCaps", wt.USHORT),
        ("NumberFeatureDataIndices", wt.USHORT),
    ]


class HIDP_VALUE_CAPS(ctypes.Structure):
    _fields_ = [
        ("UsagePage", wt.USHORT),
        ("ReportID", ctypes.c_ubyte),
        ("IsAlias", ctypes.c_ubyte),
        ("BitField", wt.USHORT),
        ("LinkCollection", wt.USHORT),
        ("LinkUsage", wt.USHORT),
        ("LinkUsagePage", wt.USHORT),
        ("IsRange", ctypes.c_ubyte),
        ("IsStringRange", ctypes.c_ubyte),
        ("IsDesignatorRange", ctypes.c_ubyte),
        ("IsAbsolute", ctypes.c_ubyte),
        ("HasNull", ctypes.c_ubyte),
        ("Reserved", ctypes.c_ubyte),
        ("BitSize", wt.USHORT),
        ("ReportCount", wt.USHORT),
        ("Reserved2", wt.USHORT * 5),
        ("UnitsExp", wt.ULONG),
        ("Units", wt.ULONG),
        ("LogicalMin", wt.LONG),
        ("LogicalMax", wt.LONG),
        ("PhysicalMin", wt.LONG),
        ("PhysicalMax", wt.LONG),
        ("UsageMin", wt.USHORT),
        ("UsageMax", wt.USHORT),
        ("StringMin", wt.USHORT),
        ("StringMax", wt.USHORT),
        ("DesignatorMin", wt.USHORT),
        ("DesignatorMax", wt.USHORT),
        ("DataIndexMin", wt.USHORT),
        ("DataIndexMax", wt.USHORT),
    ]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ("Internal", ctypes.c_void_p),
        ("InternalHigh", ctypes.c_void_p),
        ("Offset", wt.DWORD),
        ("OffsetHigh", wt.DWORD),
        ("hEvent", ctypes.c_void_p),
    ]


_setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
_hid = ctypes.WinDLL("hid", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_cfgmgr32 = ctypes.WinDLL("cfgmgr32", use_last_error=True)

_setupapi.SetupDiGetClassDevsW.argtypes = [
    ctypes.POINTER(GUID),
    wt.LPCWSTR,
    ctypes.c_void_p,
    wt.DWORD,
]
_setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p

_setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.POINTER(GUID),
    wt.DWORD,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
]
_setupapi.SetupDiEnumDeviceInterfaces.restype = wt.BOOL

_setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
    ctypes.c_void_p,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
    ctypes.POINTER(SP_DEVINFO_DATA),
]
_setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wt.BOOL

_setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
_setupapi.SetupDiDestroyDeviceInfoList.restype = wt.BOOL

_cfgmgr32.CM_Get_Parent.argtypes = [ctypes.POINTER(wt.DWORD), wt.DWORD, wt.ULONG]
_cfgmgr32.CM_Get_Parent.restype = wt.DWORD

_cfgmgr32.CM_Get_Device_IDW.argtypes = [wt.DWORD, wt.LPWSTR, wt.ULONG, wt.ULONG]
_cfgmgr32.CM_Get_Device_IDW.restype = wt.DWORD

_kernel32.CreateFileW.argtypes = [
    wt.LPCWSTR,
    wt.DWORD,
    wt.DWORD,
    ctypes.c_void_p,
    wt.DWORD,
    wt.DWORD,
    ctypes.c_void_p,
]
_kernel32.CreateFileW.restype = ctypes.c_void_p

_kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
_kernel32.CloseHandle.restype = wt.BOOL

_kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
_kernel32.CreateEventW.restype = ctypes.c_void_p

_kernel32.ResetEvent.argtypes = [ctypes.c_void_p]
_kernel32.ResetEvent.restype = wt.BOOL

_kernel32.WriteFile.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
    ctypes.POINTER(OVERLAPPED),
]
_kernel32.WriteFile.restype = wt.BOOL

_kernel32.ReadFile.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
    ctypes.POINTER(OVERLAPPED),
]
_kernel32.ReadFile.restype = wt.BOOL

_kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, wt.DWORD]
_kernel32.WaitForSingleObject.restype = wt.DWORD

_kernel32.GetOverlappedResult.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(OVERLAPPED),
    ctypes.POINTER(wt.DWORD),
    wt.BOOL,
]
_kernel32.GetOverlappedResult.restype = wt.BOOL

_kernel32.CancelIoEx.argtypes = [ctypes.c_void_p, ctypes.POINTER(OVERLAPPED)]
_kernel32.CancelIoEx.restype = wt.BOOL

_hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
_hid.HidD_GetHidGuid.restype = None

_hid.HidD_GetAttributes.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDD_ATTRIBUTES)]
_hid.HidD_GetAttributes.restype = wt.BOOL

_hid.HidD_GetManufacturerString.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
_hid.HidD_GetManufacturerString.restype = wt.BOOL

_hid.HidD_GetProductString.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
_hid.HidD_GetProductString.restype = wt.BOOL

_hid.HidD_GetSerialNumberString.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
_hid.HidD_GetSerialNumberString.restype = wt.BOOL

_hid.HidD_GetPreparsedData.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
_hid.HidD_GetPreparsedData.restype = wt.BOOL

_hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
_hid.HidD_FreePreparsedData.restype = wt.BOOL

_hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
_hid.HidP_GetCaps.restype = wt.LONG

_hid.HidP_GetValueCaps.argtypes = [
    ctypes.c_int,
    ctypes.POINTER(HIDP_VALUE_CAPS),
    ctypes.POINTER(wt.USHORT),
    ctypes.c_void_p,
]
_hid.HidP_GetValueCaps.restype = wt.LONG

_hid.HidP_GetUsageValue.argtypes = [
    ctypes.c_int,
    wt.USHORT,
    wt.USHORT,
    wt.USHORT,
    ctypes.POINTER(wt.ULONG),
    ctypes.c_void_p,
    ctypes.c_void_p,
    wt.ULONG,
]
_hid.HidP_GetUsageValue.restype = wt.LONG

_hid.HidD_GetFeature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
_hid.HidD_GetFeature.restype = wt.BOOL

_hid.HidD_SetFeature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
_hid.HidD_SetFeature.restype = wt.BOOL

_hid.HidD_GetInputReport.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
_hid.HidD_GetInputReport.restype = wt.BOOL


def _is_valid_handle(handle: Optional[int]) -> bool:
    return bool(handle) and handle != INVALID_HANDLE_VALUE


def _get_device_id(dev_inst: int) -> str:
    buf = ctypes.create_unicode_buffer(512)
    if _cfgmgr32.CM_Get_Device_IDW(dev_inst, buf, 512, 0) == 0:
        return buf.value
    return ""


def _resolve_container_key(dev_inst: int, path: str, vid: int, pid: int, serial: str) -> str:
    """Walk parent PnP nodes to group all interfaces of one physical device."""
    cur = dev_inst
    best_id = _get_device_id(cur)
    for _ in range(4):
        parent = wt.DWORD(0)
        if _cfgmgr32.CM_Get_Parent(ctypes.byref(parent), cur, 0) != 0:
            break
        pid_str = _get_device_id(parent.value)
        if not pid_str:
            break
        upper = pid_str.upper()
        if upper.startswith("USB\\ROOT_HUB") or upper.startswith("ACPI\\") or upper.startswith("PCI\\"):
            break
        if upper.startswith("BTH\\"):
            break
        best_id = pid_str
        cur = parent.value
        # Stop at USB composite device or Bluetooth device node
        if "&MI_" not in upper and (upper.startswith("USB\\VID_") or upper.startswith("BTHENUM\\") or upper.startswith("BTHLE")):
            break

    if best_id:
        return best_id.upper()
    if serial:
        return f"HID_{vid:04X}_{pid:04X}_{serial}"
    return path.upper()


def _parse_interface_num(path: str) -> Optional[int]:
    m = _MI_RE.search(path)
    if not m:
        return None
    try:
        return int(m.group(1), 16)
    except ValueError:
        return None


def _read_hid_string(fn, handle: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    try:
        if fn(handle, buf, ctypes.sizeof(buf)):
            return buf.value.strip()
    except Exception:
        pass
    return ""


_DEVICE_LOCKS_GUARD = threading.Lock()
_DEVICE_LOCKS: dict[str, threading.RLock] = {}
_ENUM_CACHE_GUARD = threading.Lock()
_ENUM_CACHE_NODES: list[HidDeviceNode] = []
_ENUM_CACHE_TS: float = 0.0


def get_device_lock(container_key: str) -> threading.RLock:
    """Return a re-entrant per-container lock coordinating monitor scans and control writes."""
    key = (container_key or "__global__").upper()
    with _DEVICE_LOCKS_GUARD:
        lock = _DEVICE_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _DEVICE_LOCKS[key] = lock
        return lock


@contextmanager
def device_io_guard(container_key: str) -> Iterator[None]:
    """Context manager serializing HID I/O access to a physical device container."""
    lock = get_device_lock(container_key)
    lock.acquire()
    try:
        yield
    finally:
        lock.release()


def invalidate_hid_enum_cache() -> None:
    global _ENUM_CACHE_TS, _ENUM_CACHE_NODES
    with _ENUM_CACHE_GUARD:
        _ENUM_CACHE_TS = 0.0
        _ENUM_CACHE_NODES = []


def enumerate_hid_devices(max_age_sec: float = 0.0) -> list[HidDeviceNode]:
    """Enumerate all currently present HID device interfaces with zero-access open."""
    global _ENUM_CACHE_TS, _ENUM_CACHE_NODES
    if max_age_sec > 0.0:
        with _ENUM_CACHE_GUARD:
            if _ENUM_CACHE_NODES and (time.monotonic() - _ENUM_CACHE_TS) <= max_age_sec:
                return list(_ENUM_CACHE_NODES)

    guid = GUID()
    _hid.HidD_GetHidGuid(ctypes.byref(guid))
    hdev = _setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid),
        None,
        None,
        DIGCF_PRESENT | DIGCF_DEVICEINTERFACE,
    )
    if not _is_valid_handle(hdev):
        return []

    nodes: list[HidDeviceNode] = []
    detail_cb = 8 if IS_64BIT else 6

    try:
        idx = 0
        while True:
            did = SP_DEVICE_INTERFACE_DATA()
            did.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
            if not _setupapi.SetupDiEnumDeviceInterfaces(
                hdev, None, ctypes.byref(guid), idx, ctypes.byref(did)
            ):
                break
            idx += 1

            req = wt.DWORD(0)
            _setupapi.SetupDiGetDeviceInterfaceDetailW(
                hdev, ctypes.byref(did), None, 0, ctypes.byref(req), None
            )
            if req.value <= 4:
                continue

            buf = ctypes.create_string_buffer(req.value)
            ctypes.cast(buf, ctypes.POINTER(wt.DWORD))[0] = detail_cb
            dev_info = SP_DEVINFO_DATA()
            dev_info.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)
            if not _setupapi.SetupDiGetDeviceInterfaceDetailW(
                hdev,
                ctypes.byref(did),
                buf,
                req.value,
                None,
                ctypes.byref(dev_info),
            ):
                continue

            path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
            handle = _kernel32.CreateFileW(
                path,
                0,
                FILE_SHARE_READ | FILE_SHARE_WRITE,
                None,
                OPEN_EXISTING,
                0,
                None,
            )
            if not _is_valid_handle(handle):
                continue

            try:
                attr = HIDD_ATTRIBUTES()
                attr.Size = ctypes.sizeof(HIDD_ATTRIBUTES)
                if not _hid.HidD_GetAttributes(handle, ctypes.byref(attr)):
                    continue

                manufacturer = _read_hid_string(_hid.HidD_GetManufacturerString, handle)
                product = _read_hid_string(_hid.HidD_GetProductString, handle)
                serial = _read_hid_string(_hid.HidD_GetSerialNumberString, handle)

                caps = HIDP_CAPS()
                value_caps: list[HidValueCapInfo] = []
                ppd = ctypes.c_void_p()
                if _hid.HidD_GetPreparsedData(handle, ctypes.byref(ppd)) and ppd.value:
                    try:
                        if _hid.HidP_GetCaps(ppd, ctypes.byref(caps)) == HIDP_STATUS_SUCCESS:
                            for rtype, cnt in (
                                (0, caps.NumberInputValueCaps),
                                (1, caps.NumberOutputValueCaps),
                                (2, caps.NumberFeatureValueCaps),
                            ):
                                if cnt <= 0:
                                    continue
                                arr = (HIDP_VALUE_CAPS * cnt)()
                                n = wt.USHORT(cnt)
                                if _hid.HidP_GetValueCaps(rtype, arr, ctypes.byref(n), ppd) == HIDP_STATUS_SUCCESS:
                                    for i in range(n.value):
                                        vc = arr[i]
                                        value_caps.append(
                                            HidValueCapInfo(
                                                report_type=rtype,
                                                usage_page=vc.UsagePage,
                                                report_id=vc.ReportID,
                                                usage_min=vc.UsageMin,
                                                usage_max=vc.UsageMax,
                                                logical_min=vc.LogicalMin,
                                                logical_max=vc.LogicalMax,
                                                bit_size=vc.BitSize,
                                                report_count=vc.ReportCount,
                                            )
                                        )
                    finally:
                        _hid.HidD_FreePreparsedData(ppd)

                upper_path = path.upper()
                is_bt = (
                    "BTHENUM" in upper_path
                    or "BTHLEDEVICE" in upper_path
                    or "{00001812-0000-1000-8000-00805F9B34FB}" in upper_path
                    or "VID&02" in upper_path
                    or "VID&01" in upper_path
                )
                container_key = _resolve_container_key(
                    dev_info.DevInst, path, attr.VendorID, attr.ProductID, serial
                )

                nodes.append(
                    HidDeviceNode(
                        path=path,
                        vid=attr.VendorID,
                        pid=attr.ProductID,
                        version=attr.VersionNumber,
                        manufacturer=manufacturer,
                        product=product,
                        serial=serial,
                        usage_page=caps.UsagePage,
                        usage=caps.Usage,
                        in_len=caps.InputReportByteLength,
                        out_len=caps.OutputReportByteLength,
                        feat_len=caps.FeatureReportByteLength,
                        interface_num=_parse_interface_num(path),
                        is_bluetooth=is_bt,
                        container_key=container_key,
                        value_caps=value_caps,
                    )
                )
            finally:
                _kernel32.CloseHandle(handle)
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(hdev)

    with _ENUM_CACHE_GUARD:
        _ENUM_CACHE_NODES = list(nodes)
        _ENUM_CACHE_TS = time.monotonic()

    return nodes


def group_hid_nodes(nodes: list[HidDeviceNode]) -> list[PhysicalHidGroup]:
    """Group enumerated HID collections by physical container device."""
    grouped: dict[str, list[HidDeviceNode]] = defaultdict(list)
    for node in nodes:
        key = node.container_key or f"{node.vid:04X}:{node.pid:04X}"
        grouped[key].append(node)

    groups: list[PhysicalHidGroup] = []
    for key, grp_nodes in grouped.items():
        first = grp_nodes[0]
        mfr = next((n.manufacturer for n in grp_nodes if n.manufacturer), "")
        prod = next((n.product for n in grp_nodes if n.product), "")
        ser = next((n.serial for n in grp_nodes if n.serial), "")
        is_bt = any(n.is_bluetooth for n in grp_nodes)
        groups.append(
            PhysicalHidGroup(
                container_key=key,
                vid=first.vid,
                pid=first.pid,
                manufacturer=mfr,
                product=prod,
                serial=ser,
                is_bluetooth=is_bt,
                nodes=grp_nodes,
            )
        )
    return groups


class HidConnection:
    """Shared-access overlapped Win32 HID device handle."""

    def __init__(self, node: HidDeviceNode, read_write: bool = True) -> None:
        self.node = node
        self.read_write = read_write
        self._handle: Optional[int] = None
        self._ev_write: Optional[int] = None
        self._ev_read: Optional[int] = None

    def open(self) -> bool:
        if _is_valid_handle(self._handle):
            return True
        access = (GENERIC_READ | GENERIC_WRITE) if self.read_write else 0
        flags = FILE_FLAG_OVERLAPPED if self.read_write else 0
        h = _kernel32.CreateFileW(
            self.node.path,
            access,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            flags,
            None,
        )
        if not _is_valid_handle(h):
            return False
        self._handle = h
        if self.read_write:
            self._ev_write = _kernel32.CreateEventW(None, True, False, None)
            self._ev_read = _kernel32.CreateEventW(None, True, False, None)
        return True

    def close(self) -> None:
        if self._ev_write:
            _kernel32.CloseHandle(self._ev_write)
            self._ev_write = None
        if self._ev_read:
            _kernel32.CloseHandle(self._ev_read)
            self._ev_read = None
        if _is_valid_handle(self._handle):
            _kernel32.CloseHandle(self._handle)
        self._handle = None

    def __enter__(self) -> "HidConnection":
        if not self.open():
            raise OSError(f"Failed to open HID device: {self.node.path}")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def write(self, data: bytes | list[int], timeout_ms: int = 500) -> bool:
        if not _is_valid_handle(self._handle):
            return False
        payload = bytes(data)
        target_len = self.node.out_len or len(payload)
        if len(payload) < target_len:
            payload = payload + bytes(target_len - len(payload))
        elif len(payload) > target_len:
            payload = payload[:target_len]

        _kernel32.ResetEvent(self._ev_write)
        ov = OVERLAPPED(hEvent=self._ev_write)
        buf = (ctypes.c_ubyte * len(payload))(*payload)
        written = wt.DWORD(0)

        ok = _kernel32.WriteFile(
            self._handle, buf, len(payload), ctypes.byref(written), ctypes.byref(ov)
        )
        if ok:
            return True

        err = ctypes.get_last_error()
        if err != ERROR_IO_PENDING:
            return False

        wait = _kernel32.WaitForSingleObject(self._ev_write, timeout_ms)
        if wait == WAIT_OBJECT_0:
            return bool(
                _kernel32.GetOverlappedResult(
                    self._handle, ctypes.byref(ov), ctypes.byref(written), False
                )
            )
        _kernel32.CancelIoEx(self._handle, ctypes.byref(ov))
        _kernel32.GetOverlappedResult(self._handle, ctypes.byref(ov), ctypes.byref(written), True)
        return False

    def read(self, timeout_ms: int = 500, length: Optional[int] = None) -> Optional[bytes]:
        if not _is_valid_handle(self._handle):
            return None
        read_len = length or self.node.in_len or 64
        _kernel32.ResetEvent(self._ev_read)
        ov = OVERLAPPED(hEvent=self._ev_read)
        buf = (ctypes.c_ubyte * read_len)()
        readn = wt.DWORD(0)

        ok = _kernel32.ReadFile(
            self._handle, buf, read_len, ctypes.byref(readn), ctypes.byref(ov)
        )
        if ok:
            return bytes(buf[: readn.value])

        err = ctypes.get_last_error()
        if err != ERROR_IO_PENDING:
            return None

        wait = _kernel32.WaitForSingleObject(self._ev_read, timeout_ms)
        if wait == WAIT_OBJECT_0:
            if _kernel32.GetOverlappedResult(
                self._handle, ctypes.byref(ov), ctypes.byref(readn), False
            ):
                return bytes(buf[: readn.value])
            return None

        _kernel32.CancelIoEx(self._handle, ctypes.byref(ov))
        _kernel32.GetOverlappedResult(self._handle, ctypes.byref(ov), ctypes.byref(readn), True)
        return None

    def drain(self, max_reads: int = 16) -> None:
        for _ in range(max_reads):
            if self.read(timeout_ms=8) is None:
                break

    def write_read(
        self,
        data: bytes | list[int],
        timeout_ms: int = 600,
        match_fn: Optional[Callable[[bytes], bool]] = None,
        max_packets: int = 12,
    ) -> Optional[bytes]:
        if not self.write(data, timeout_ms=min(timeout_ms, 400)):
            return None
        deadline = time.monotonic() + (timeout_ms / 1000.0)
        for _ in range(max_packets):
            rem = int((deadline - time.monotonic()) * 1000)
            if rem <= 0:
                break
            pkt = self.read(timeout_ms=rem)
            if pkt is None:
                break
            if match_fn is None or match_fn(pkt):
                return pkt
        return None

    def get_feature(self, report_id: int, length: Optional[int] = None) -> Optional[bytes]:
        if not _is_valid_handle(self._handle):
            return None
        flen = length or self.node.feat_len
        if flen <= 0:
            return None
        buf = (ctypes.c_ubyte * flen)()
        buf[0] = report_id & 0xFF
        if _hid.HidD_GetFeature(self._handle, buf, flen):
            return bytes(buf)
        return None

    def set_feature(self, data: bytes | list[int], length: Optional[int] = None) -> bool:
        if not _is_valid_handle(self._handle):
            return False
        payload = bytes(data)
        flen = length or self.node.feat_len or len(payload)
        if len(payload) < flen:
            payload = payload + bytes(flen - len(payload))
        elif len(payload) > flen:
            payload = payload[:flen]
        buf = (ctypes.c_ubyte * flen)(*payload)
        return bool(_hid.HidD_SetFeature(self._handle, buf, flen))

    def get_input_report(self, report_id: int, length: Optional[int] = None) -> Optional[bytes]:
        if not _is_valid_handle(self._handle):
            return None
        ilen = length or self.node.in_len
        if ilen <= 0:
            return None
        buf = (ctypes.c_ubyte * ilen)()
        buf[0] = report_id & 0xFF
        if _hid.HidD_GetInputReport(self._handle, buf, ilen):
            return bytes(buf)
        return None


def read_standard_usage_value(node: HidDeviceNode, cap: HidValueCapInfo) -> Optional[int]:
    """Read a HID battery usage value via HidD_GetFeature/GetInputReport + HidP_GetUsageValue."""
    h = _kernel32.CreateFileW(
        node.path,
        0,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        None,
        OPEN_EXISTING,
        0,
        None,
    )
    if not _is_valid_handle(h):
        # Retry with GENERIC_READ if needed
        h = _kernel32.CreateFileW(
            node.path,
            GENERIC_READ,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            0,
            None,
        )
        if not _is_valid_handle(h):
            return None

    try:
        ppd = ctypes.c_void_p()
        if not _hid.HidD_GetPreparsedData(h, ctypes.byref(ppd)) or not ppd.value:
            return None
        try:
            if cap.report_type == 2 and node.feat_len > 0:
                buf = (ctypes.c_ubyte * node.feat_len)()
                buf[0] = cap.report_id & 0xFF
                if not _hid.HidD_GetFeature(h, buf, node.feat_len):
                    return None
                rlen = node.feat_len
            elif cap.report_type == 0 and node.in_len > 0:
                buf = (ctypes.c_ubyte * node.in_len)()
                buf[0] = cap.report_id & 0xFF
                if not _hid.HidD_GetInputReport(h, buf, node.in_len):
                    return None
                rlen = node.in_len
            else:
                return None

            val = wt.ULONG(0)
            status = _hid.HidP_GetUsageValue(
                cap.report_type,
                cap.usage_page,
                0,
                cap.usage_min,
                ctypes.byref(val),
                ppd,
                buf,
                rlen,
            )
            if status == HIDP_STATUS_SUCCESS:
                return int(val.value)
            return None
        finally:
            _hid.HidD_FreePreparsedData(ppd)
    finally:
        _kernel32.CloseHandle(h)
