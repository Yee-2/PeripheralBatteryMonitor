"""Base interface and shared helpers for brand-specific HID hardware control adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Mapping, Optional

from src.backends.base import PhysicalHidGroup
from src.controls.models import ControlResult, DeviceParam
from src.models import DeviceInfo


class VendorControlAdapter(ABC):
    """Abstract base class for brand-specific hardware parameter read/write adapters."""

    vendor_name: str = "generic"

    @abstractmethod
    def supports(self, device: DeviceInfo, group: Optional[PhysicalHidGroup] = None) -> bool:
        """Return True if this adapter handles hardware controls for the given device."""

    @abstractmethod
    def read_params(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        cached: Mapping[str, Any],
    ) -> list[DeviceParam]:
        """Probe and return supported hardware parameters for this device."""

    @abstractmethod
    def apply_param(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        key: str,
        value: Any,
    ) -> ControlResult:
        """Apply a single hardware parameter value to the device."""
