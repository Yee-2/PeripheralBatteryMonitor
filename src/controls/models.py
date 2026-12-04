"""Data models for device control parameters and operation results."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class ParamType(str, Enum):
    SLIDER = "slider"
    CHOICE = "choice"
    TOGGLE = "toggle"
    INFO = "info"


@dataclass(slots=True)
class DeviceParam:
    """Represents a single readable/writable hardware or OS parameter for a peripheral."""

    key: str
    label: str
    section: str
    param_type: ParamType
    value: Any
    min_val: int = 0
    max_val: int = 100
    step: int = 1
    unit: str = ""
    choices: list[tuple[str, Any]] = field(default_factory=list)
    presets: list[tuple[str, Any]] = field(default_factory=list)
    hint: str = ""
    writable: bool = True
    readable: bool = True


@dataclass(slots=True)
class ControlResult:
    """Outcome of applying a device parameter change."""

    ok: bool
    key: str
    value: Any
    message: str
