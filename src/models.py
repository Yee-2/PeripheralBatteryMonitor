"""Core data models for devices, HID nodes, and battery states."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class DeviceCategory(str, Enum):
    MOUSE = "mouse"
    HEADSET = "headset"
    KEYBOARD = "keyboard"
    OTHER = "other"

    @property
    def label(self) -> str:
        return {
            DeviceCategory.MOUSE: "鼠标",
            DeviceCategory.HEADSET: "耳机",
            DeviceCategory.KEYBOARD: "键盘",
            DeviceCategory.OTHER: "其他外设",
        }[self]


class ConnectionType(str, Enum):
    BLUETOOTH = "bluetooth"
    WIRELESS_24G = "wireless_24g"
    WIRED = "wired"

    @property
    def label(self) -> str:
        return {
            ConnectionType.BLUETOOTH: "蓝牙",
            ConnectionType.WIRELESS_24G: "2.4G无线",
            ConnectionType.WIRED: "有线",
        }[self]


class BatteryStatus(str, Enum):
    DISCHARGING = "discharging"
    CHARGING = "charging"
    FULL = "full"
    WIRED_POWER = "wired_power"
    SLEEPING = "sleeping"
    UNKNOWN = "unknown"

    @property
    def label(self) -> str:
        return {
            BatteryStatus.DISCHARGING: "使用中",
            BatteryStatus.CHARGING: "充电中",
            BatteryStatus.FULL: "已充满",
            BatteryStatus.WIRED_POWER: "有线供电",
            BatteryStatus.SLEEPING: "休眠中",
            BatteryStatus.UNKNOWN: "未知",
        }[self]


@dataclass(slots=True)
class HidValueCapInfo:
    """Simplified HID value capability descriptor."""

    report_type: int  # 0=Input, 1=Output, 2=Feature
    usage_page: int
    report_id: int
    usage_min: int
    usage_max: int
    logical_min: int
    logical_max: int
    bit_size: int = 8
    report_count: int = 1


@dataclass(slots=True)
class HidDeviceNode:
    """Enumerated Windows HID collection node."""

    path: str
    vid: int
    pid: int
    version: int = 0
    manufacturer: str = ""
    product: str = ""
    serial: str = ""
    usage_page: int = 0
    usage: int = 0
    in_len: int = 0
    out_len: int = 0
    feat_len: int = 0
    interface_num: Optional[int] = None
    is_bluetooth: bool = False
    container_key: str = ""
    value_caps: list[HidValueCapInfo] = field(default_factory=list)


@dataclass(slots=True)
class DeviceInfo:
    """Normalized monitored peripheral state."""

    device_id: str
    name: str
    brand: str
    category: DeviceCategory
    connection: ConnectionType
    battery_percent: Optional[int] = None
    status: BatteryStatus = BatteryStatus.UNKNOWN
    voltage_mv: Optional[int] = None
    protocol: str = ""
    vid: Optional[int] = None
    pid: Optional[int] = None
    bt_address: Optional[str] = None
    is_online: bool = True
    last_updated: datetime = field(default_factory=datetime.now)
    extra: dict[str, Any] = field(default_factory=dict)

    def normalized_mac(self) -> Optional[str]:
        if not self.bt_address:
            return None
        hex_only = "".join(ch for ch in self.bt_address.upper() if ch in "0123456789ABCDEF")
        if len(hex_only) == 12:
            return hex_only
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "name": self.name,
            "brand": self.brand,
            "category": self.category.value,
            "category_label": self.category.label,
            "connection": self.connection.value,
            "connection_label": self.connection.label,
            "battery_percent": self.battery_percent,
            "status": self.status.value,
            "status_label": self.status.label,
            "voltage_mv": self.voltage_mv,
            "protocol": self.protocol,
            "vid": f"0x{self.vid:04X}" if self.vid is not None else None,
            "pid": f"0x{self.pid:04X}" if self.pid is not None else None,
            "bt_address": self.bt_address,
            "is_online": self.is_online,
            "last_updated": self.last_updated.isoformat(timespec="seconds"),
            "extra": self.extra,
        }
