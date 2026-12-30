"""Modular hardware HID parameter dispatcher and backward-compatible packet helper re-exports."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from src.backends.base import PhysicalHidGroup
from src.backends.hid_transport import device_io_guard, enumerate_hid_devices, group_hid_nodes
from src.backends.protocols.logitech import LOGITECH_VID
from src.controls.models import ControlResult, DeviceParam
from src.controls.vendors import ALL_VENDOR_ADAPTERS
from src.controls.vendors.asus_rog import (
    build_asus_rog_commit,
    build_asus_rog_set_brightness,
    build_asus_rog_set_dpi,
    build_asus_rog_set_lod,
    build_asus_rog_set_polling_rate,
    build_asus_rog_set_sleep_time,
)
from src.controls.vendors.compx import (
    build_compx_read_reg,
    build_compx_set_angle_snap,
    build_compx_set_debounce,
    build_compx_set_dpi,
    build_compx_set_lod,
    build_compx_set_motion_sync,
    build_compx_set_polling_rate,
    build_compx_set_sleep_time,
    parse_compx_dpi_response,
    parse_compx_polling_response,
)
from src.controls.vendors.corsair import (
    build_bragi_set_prop,
    build_void_sidetone,
    build_void_voice_prompt,
)
from src.controls.vendors.hyperx import (
    build_hyperx_alpha_inactive,
    build_hyperx_alpha_mic_mute,
    build_hyperx_alpha_sidetone,
    build_hyperx_alpha_voice_prompt,
)
from src.controls.vendors.logitech import (
    build_logi_set_backlight,
    build_logi_set_current_profile,
    build_logi_set_dpi,
    build_logi_set_extended_report_rate,
    build_logi_set_fn_inversion,
    build_logi_set_hires_wheel_mode,
    build_logi_set_onboard_mode,
    build_logi_set_report_rate,
    build_logi_set_rgb_effect,
    build_logi_set_sidetone,
    build_logi_set_smartshift,
    parse_logi_backlight_status,
    parse_logi_current_dpi,
    parse_logi_current_profile,
    parse_logi_dpi_list,
    parse_logi_extended_current_rate,
    parse_logi_extended_report_rates,
    parse_logi_fn_inversion,
    parse_logi_hires_wheel_mode,
    parse_logi_onboard_desc,
    parse_logi_onboard_mode,
    parse_logi_report_rate_mask,
    parse_logi_smartshift_status,
)
from src.controls.vendors.mchose import (
    MCHOSE_EQ_CHOICES,
    build_mchose_get_eq,
    build_mchose_get_sidetone,
    build_mchose_get_sleep_time,
    build_mchose_get_surround,
    build_mchose_set_eq,
    build_mchose_set_sidetone,
    build_mchose_set_sleep_time,
    build_mchose_set_surround,
    parse_mchose_eq_response,
    parse_mchose_sidetone_response,
    parse_mchose_sleep_response,
    parse_mchose_surround_response,
)
from src.controls.vendors.razer import (
    build_razer_get_brightness,
    build_razer_get_dpi,
    build_razer_get_idle_time,
    build_razer_get_low_battery_threshold,
    build_razer_get_polling_rate,
    build_razer_set_brightness,
    build_razer_set_dpi,
    build_razer_set_idle_time,
    build_razer_set_led_effect,
    build_razer_set_low_battery_threshold,
    build_razer_set_polling_rate,
    parse_razer_brightness_response,
    parse_razer_dpi_response,
    parse_razer_idle_response,
    parse_razer_low_battery_response,
    parse_razer_polling_response,
)
from src.controls.vendors.steelseries import (
    build_steelseries_bt_auto_enable,
    build_steelseries_bt_call_atten,
    build_steelseries_inactive_time,
    build_steelseries_mic_led,
    build_steelseries_mouse_dpi,
    build_steelseries_mouse_led,
    build_steelseries_mouse_polling,
    build_steelseries_mouse_sleep,
    build_steelseries_sidetone,
    build_steelseries_volume_limiter,
)
from src.models import ConnectionType, DeviceInfo

__all__ = [
    "MCHOSE_EQ_CHOICES",
    "read_hid_hardware_params",
    "apply_hid_hardware_param",
    "parse_logi_dpi_list",
    "parse_logi_current_dpi",
    "build_logi_set_dpi",
    "parse_logi_report_rate_mask",
    "build_logi_set_report_rate",
    "parse_logi_extended_report_rates",
    "parse_logi_extended_current_rate",
    "build_logi_set_extended_report_rate",
    "parse_logi_smartshift_status",
    "build_logi_set_smartshift",
    "parse_logi_hires_wheel_mode",
    "build_logi_set_hires_wheel_mode",
    "parse_logi_onboard_desc",
    "parse_logi_onboard_mode",
    "build_logi_set_onboard_mode",
    "parse_logi_current_profile",
    "build_logi_set_current_profile",
    "parse_logi_fn_inversion",
    "build_logi_set_fn_inversion",
    "parse_logi_backlight_status",
    "build_logi_set_backlight",
    "build_logi_set_sidetone",
    "build_logi_set_rgb_effect",
    "build_mchose_get_eq",
    "parse_mchose_eq_response",
    "build_mchose_set_eq",
    "build_mchose_get_sidetone",
    "parse_mchose_sidetone_response",
    "build_mchose_set_sidetone",
    "build_mchose_get_surround",
    "parse_mchose_surround_response",
    "build_mchose_set_surround",
    "build_mchose_get_sleep_time",
    "parse_mchose_sleep_response",
    "build_mchose_set_sleep_time",
    "build_razer_get_dpi",
    "parse_razer_dpi_response",
    "build_razer_set_dpi",
    "build_razer_get_polling_rate",
    "parse_razer_polling_response",
    "build_razer_set_polling_rate",
    "build_razer_get_brightness",
    "parse_razer_brightness_response",
    "build_razer_set_brightness",
    "build_razer_set_led_effect",
    "build_razer_get_idle_time",
    "parse_razer_idle_response",
    "build_razer_set_idle_time",
    "build_razer_get_low_battery_threshold",
    "parse_razer_low_battery_response",
    "build_razer_set_low_battery_threshold",
    "build_steelseries_sidetone",
    "build_steelseries_inactive_time",
    "build_steelseries_mic_led",
    "build_steelseries_volume_limiter",
    "build_steelseries_bt_auto_enable",
    "build_steelseries_bt_call_atten",
    "build_steelseries_mouse_dpi",
    "build_steelseries_mouse_polling",
    "build_steelseries_mouse_sleep",
    "build_steelseries_mouse_led",
    "build_hyperx_alpha_sidetone",
    "build_hyperx_alpha_inactive",
    "build_hyperx_alpha_voice_prompt",
    "build_hyperx_alpha_mic_mute",
    "build_bragi_set_prop",
    "build_void_sidetone",
    "build_void_voice_prompt",
    "build_asus_rog_set_dpi",
    "build_asus_rog_set_polling_rate",
    "build_asus_rog_set_sleep_time",
    "build_asus_rog_set_lod",
    "build_asus_rog_set_brightness",
    "build_asus_rog_commit",
    "build_compx_read_reg",
    "build_compx_set_dpi",
    "parse_compx_dpi_response",
    "build_compx_set_polling_rate",
    "parse_compx_polling_response",
    "build_compx_set_sleep_time",
    "build_compx_set_debounce",
    "build_compx_set_lod",
    "build_compx_set_motion_sync",
    "build_compx_set_angle_snap",
]


def _find_matching_hid_group(device: DeviceInfo) -> Optional[PhysicalHidGroup]:
    groups = group_hid_nodes(enumerate_hid_devices(max_age_sec=1.5))
    target_key = device.extra.get("container_key")
    if target_key:
        for g in groups:
            if g.container_key == target_key:
                return g
    if device.vid is not None and device.pid is not None:
        for g in groups:
            if g.vid == device.vid and g.pid == device.pid:
                return g
    return None


def read_hid_hardware_params(
    device: DeviceInfo,
    cached_values: Optional[Mapping[str, Any]] = None,
) -> list[DeviceParam]:
    """Read hardware-specific parameters for supported brands using modular vendor adapters."""
    if device.connection == ConnectionType.BLUETOOTH and device.vid != LOGITECH_VID:
        return []
    group = _find_matching_hid_group(device)
    if group is None:
        return []

    cached = cached_values or {}
    with device_io_guard(group.container_key):
        for adapter in ALL_VENDOR_ADAPTERS:
            if adapter.supports(device, group):
                return adapter.read_params(device, group, cached)
    return []


def apply_hid_hardware_param(device: DeviceInfo, key: str, value: Any) -> ControlResult:
    """Apply hardware-specific parameter update via matching vendor adapter."""
    group = _find_matching_hid_group(device)
    if group is None:
        return ControlResult(False, key, value, "设备已断开或未找到对应 HID 接口")

    with device_io_guard(group.container_key):
        for adapter in ALL_VENDOR_ADAPTERS:
            if adapter.supports(device, group):
                return adapter.apply_param(device, group, key, value)
    return ControlResult(False, key, value, f"不支持的硬件参数：{key}")
