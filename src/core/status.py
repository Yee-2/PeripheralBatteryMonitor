"""Unified device battery & connection status formatting shared across all UI surfaces."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from src.models import BatteryStatus, ConnectionType, DeviceInfo


@dataclass(frozen=True, slots=True)
class DeviceBatteryDisplay:
    """Normalized display descriptor so cards, tray, popup, rail, and panel agree."""

    primary_text: str      # e.g. "86%", "0%", "未知", "有线供电", "休眠", "离线"
    short_text: str        # compact variant for tray / rail, e.g. "86%", "?", "--", "有线"
    status_text: str       # human status text, e.g. "使用中", "充电中", "休眠中 · 缓存电量"
    icon_name: str         # Lucide icon name or ""
    show_bar: bool
    show_pin: bool
    is_warning: bool
    is_unknown: bool
    is_wired: bool
    is_sleeping: bool
    is_offline: bool
    is_charging: bool


def describe_device_battery(device: DeviceInfo, low_threshold: int = 20) -> DeviceBatteryDisplay:
    """Return consistent display metadata matching the v3.1.0 state truth table.

    - Normal battery reading (1..100): real percentage
    - Battery == 0: "0%" with low-battery warning
    - Wireless/BT with battery None: "未知" / "电量未知" (never mislabeled "有线")
    - Confirmed wired power (BatteryStatus.WIRED_POWER): "有线供电"
    - Sleeping (BatteryStatus.SLEEPING): "休眠中", marking cached battery when present
    - Disconnected (not is_online and not sleeping): "离线"
    """
    pct = device.battery_percent
    status = device.status
    is_online = bool(device.is_online)
    is_wired_conn = device.connection == ConnectionType.WIRED

    # Confirmed sleeping state (e.g., 2.4G dongle present, peripheral asleep)
    if status == BatteryStatus.SLEEPING:
        if pct is not None:
            return DeviceBatteryDisplay(
                primary_text=f"{pct}%",
                short_text=f"{pct}%",
                status_text="休眠中 · 缓存电量",
                icon_name="sleep",
                show_bar=True,
                show_pin=True,
                is_warning=pct <= low_threshold,
                is_unknown=False,
                is_wired=False,
                is_sleeping=True,
                is_offline=False,
                is_charging=False,
            )
        return DeviceBatteryDisplay(
            primary_text="休眠",
            short_text="休眠",
            status_text="休眠中 · 电量未知",
            icon_name="sleep",
            show_bar=False,
            show_pin=False,
            is_warning=False,
            is_unknown=True,
            is_wired=False,
            is_sleeping=True,
            is_offline=False,
            is_charging=False,
        )

    # Disconnected / offline
    if not is_online:
        return DeviceBatteryDisplay(
            primary_text="离线",
            short_text="离线",
            status_text="已断开连接",
            icon_name="warning",
            show_bar=False,
            show_pin=False,
            is_warning=False,
            is_unknown=True,
            is_wired=False,
            is_sleeping=False,
            is_offline=True,
            is_charging=False,
        )

    # Confirmed wired power supply (no battery telemetry)
    if status == BatteryStatus.WIRED_POWER and pct is None:
        return DeviceBatteryDisplay(
            primary_text="有线供电",
            short_text="有线",
            status_text="有线供电",
            icon_name="wired",
            show_bar=False,
            show_pin=False,
            is_warning=False,
            is_unknown=False,
            is_wired=True,
            is_sleeping=False,
            is_offline=False,
            is_charging=False,
        )

    # Unknown battery on wireless / Bluetooth / non-wired-power devices
    if pct is None:
        return DeviceBatteryDisplay(
            primary_text="电量未知" if not is_wired_conn else "未知",
            short_text="--",
            status_text="读取失败 · 电量未知" if not is_wired_conn else "电量未知",
            icon_name="warning",
            show_bar=False,
            show_pin=False,
            is_warning=False,
            is_unknown=True,
            is_wired=False,
            is_sleeping=False,
            is_offline=False,
            is_charging=False,
        )

    # Valid battery reading (0..100)
    clamped = max(0, min(100, int(pct)))
    is_charging = status == BatteryStatus.CHARGING
    is_full = status == BatteryStatus.FULL
    is_warning = (clamped == 0) or (
        not is_charging and not is_full and clamped <= max(0, int(low_threshold))
    )

    if clamped == 0 and not is_charging:
        status_text = "电量耗尽 · 低电量警告"
        icon_name = "warning"
    elif is_charging:
        status_text = "充电中"
        icon_name = "bolt"
    elif is_full:
        status_text = "已充满"
        icon_name = "check"
    elif is_warning:
        status_text = "低电量"
        icon_name = "warning"
    else:
        status_text = status.label if status != BatteryStatus.UNKNOWN else "使用中"
        icon_name = ""

    return DeviceBatteryDisplay(
        primary_text=f"{clamped}%",
        short_text=f"{clamped}%",
        status_text=status_text,
        icon_name=icon_name,
        show_bar=True,
        show_pin=True,
        is_warning=is_warning,
        is_unknown=False,
        is_wired=False,
        is_sleeping=False,
        is_offline=False,
        is_charging=is_charging,
    )


def format_voltage(voltage_mv: Optional[int]) -> str:
    if voltage_mv is None or voltage_mv <= 0:
        return "未知"
    return f"{voltage_mv} mV ({voltage_mv / 1000.0:.2f} V)"


def format_remaining_time(hours: Optional[float]) -> str:
    """Format estimated remaining runtime without misleading false precision."""
    if hours is None or hours <= 0:
        return "数据积累中"
    if hours < 1.0:
        mins = max(5, int(round((hours * 60) / 5.0) * 5))
        return f"约 {mins} 分钟"
    if hours < 2.0:
        h = int(hours)
        m = int(round(((hours - h) * 60) / 10.0) * 10)
        if m >= 60:
            return f"约 {h + 1} 小时"
        return f"约 {h} 小时 {m} 分钟" if m >= 10 else f"约 {h} 小时"
    if hours < 48.0:
        return f"约 {int(round(hours))} 小时"
    days = hours / 24.0
    return f"约 {days:.1f} 天"
