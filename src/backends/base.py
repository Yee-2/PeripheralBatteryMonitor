"""Abstract base classes for backends and USB HID protocol handlers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional

from src.models import DeviceInfo, HidDeviceNode


@dataclass
class PhysicalHidGroup:
    """All HID collections belonging to a single physical USB/BT device."""

    container_key: str
    vid: int
    pid: int
    manufacturer: str = ""
    product: str = ""
    serial: str = ""
    is_bluetooth: bool = False
    nodes: list[HidDeviceNode] = field(default_factory=list)

    def find_nodes(
        self,
        *,
        usage_page: Optional[int] = None,
        usage: Optional[int] = None,
        interface_num: Optional[int] = None,
        min_in_len: int = 0,
        min_out_len: int = 0,
        min_feat_len: int = 0,
    ) -> list[HidDeviceNode]:
        result: list[HidDeviceNode] = []
        for node in self.nodes:
            if usage_page is not None and node.usage_page != usage_page:
                continue
            if usage is not None and node.usage != usage:
                continue
            if interface_num is not None and node.interface_num != interface_num:
                continue
            if node.in_len < min_in_len:
                continue
            if node.out_len < min_out_len:
                continue
            if node.feat_len < min_feat_len:
                continue
            result.append(node)
        return result

    def best_name(self, fallback: str = "") -> str:
        for node in self.nodes:
            if node.product and not node.product.lower().startswith("usb receiver"):
                return node.product.strip()
        if self.product and not self.product.lower().startswith("usb receiver"):
            return self.product.strip()
        if fallback:
            return fallback
        if self.product:
            return self.product.strip()
        return f"USB Device {self.vid:04X}:{self.pid:04X}"

    def all_usages(self) -> list[tuple[Optional[int], int, int]]:
        return [(n.interface_num, n.usage_page, n.usage) for n in self.nodes]


class BatteryBackend(ABC):
    """Base interface for Bluetooth / USB battery scanning backends."""

    name: str = "base"

    @abstractmethod
    def scan(self) -> list[DeviceInfo]:
        """Scan connected devices and return telemetry items."""


class HidProtocolHandler(ABC):
    """Base interface for brand-specific or standard HID battery protocol handlers."""

    name: str = "hid_protocol"
    priority: int = 50

    @abstractmethod
    def can_handle(self, group: PhysicalHidGroup) -> bool:
        """Return True if this protocol handler supports the given physical HID group."""

    @abstractmethod
    def query(self, group: PhysicalHidGroup) -> list[DeviceInfo]:
        """Query battery/device info from the given physical HID group."""
