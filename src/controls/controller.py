"""Unified device parameter read/write service and background QObject worker."""

from __future__ import annotations

from typing import Any, Optional

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from src.config import AppConfig
from src.controls.hid_controls import apply_hid_hardware_param, read_hid_hardware_params
from src.controls.models import ControlResult, DeviceParam
from src.controls.system_audio import apply_headset_audio_param, read_headset_audio_params
from src.controls.system_input import (
    apply_keyboard_system_param,
    apply_mouse_system_param,
    read_keyboard_system_params,
    read_mouse_system_params,
)
from src.models import DeviceCategory, DeviceInfo

_HARDWARE_PREFIXES = (
    "logi_",
    "mchose_",
    "razer_",
    "ss_",
    "hx_",
    "corsair_",
    "rog_",
    "compx_",
)


class DeviceControlService:
    """Aggregates hardware HID and Windows OS parameters for any peripheral."""

    def read_device_params(
        self,
        device: DeviceInfo,
        config: Optional[AppConfig] = None,
    ) -> list[DeviceParam]:
        params: list[DeviceParam] = []
        cached = config.saved_param_cache.get(device.device_id, {}) if config else {}

        # 1. Hardware vendor parameters (modular vendor adapters)
        try:
            params.extend(read_hid_hardware_params(device, cached_values=cached))
        except Exception:
            pass

        # 2. Category-appropriate Windows OS parameters (work across all brands & modes)
        try:
            if device.category == DeviceCategory.HEADSET:
                params.extend(read_headset_audio_params(device.name))
            elif device.category == DeviceCategory.MOUSE:
                params.extend(read_mouse_system_params())
            elif device.category == DeviceCategory.KEYBOARD:
                params.extend(read_keyboard_system_params())
        except Exception:
            pass

        return params

    def apply_device_param(self, device: DeviceInfo, key: str, value: Any) -> ControlResult:
        if key.startswith(_HARDWARE_PREFIXES):
            return apply_hid_hardware_param(device, key, value)
        if key.startswith("audio_"):
            return apply_headset_audio_param(device.name, key, value)
        if key.startswith("win_mouse_") or key == "win_wheel_lines":
            return apply_mouse_system_param(key, value)
        if key.startswith("win_kbd_"):
            return apply_keyboard_system_param(key, value)
        return ControlResult(False, key, value, f"未知参数：{key}")

    def apply_device_params_batch(
        self,
        device: DeviceInfo,
        changes: dict[str, Any],
    ) -> list[ControlResult]:
        results: list[ControlResult] = []
        for key, value in changes.items():
            results.append(self.apply_device_param(device, key, value))
        return results


class ControlWorker(QObject):
    """Runs hardware/COM parameter reads and writes off the UI thread."""

    params_loaded = pyqtSignal(str, list)  # (device_id, list[DeviceParam])
    param_applied = pyqtSignal(str, object)  # (device_id, ControlResult)
    params_batch_applied = pyqtSignal(str, list)  # (device_id, list[ControlResult])

    def __init__(self, config: Optional[AppConfig] = None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._service = DeviceControlService()
        self._config = config

    @pyqtSlot(object)
    def update_config(self, config: AppConfig) -> None:
        self._config = config

    @pyqtSlot(object)
    def load_params(self, device: DeviceInfo) -> None:
        params = self._service.read_device_params(device, config=self._config)
        self.params_loaded.emit(device.device_id, params)

    @pyqtSlot(object, str, object)
    def apply_param(self, device: DeviceInfo, key: str, value: Any) -> None:
        res = self._service.apply_device_param(device, key, value)
        self.param_applied.emit(device.device_id, res)

    @pyqtSlot(object, object)
    def apply_params_batch(self, device: DeviceInfo, changes: dict) -> None:
        results = self._service.apply_device_params_batch(device, dict(changes))
        self.params_batch_applied.emit(device.device_id, results)
