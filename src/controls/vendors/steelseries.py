"""SteelSeries Arctis / Nova headsets & Aerox / Rival mice control adapter."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from src.backends.base import PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.backends.protocols.steelseries import STEELSERIES_VID
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.controls.vendors.base import VendorControlAdapter
from src.models import DeviceCategory, DeviceInfo

SECTION_SS = "硬件参数 (SteelSeries)"


# --- Pure packet builders ---


def build_steelseries_sidetone(level_pct: int, is_nova: bool = True) -> bytes:
    pct = max(0, min(100, int(level_pct)))
    mapped = 0 if pct < 15 else (1 if pct < 45 else (2 if pct < 80 else 3))
    return bytes([0x00, 0x39, mapped]) if is_nova else bytes([0x06, 0x35, 0x01 if mapped else 0x00, 0x00, mapped * 6])


def build_steelseries_inactive_time(minutes: int, is_nova: bool = True) -> bytes:
    mins = max(0, min(90, int(minutes)))
    return bytes([0x00, 0xA3, mins]) if is_nova else bytes([0x06, 0x51, mins])


def build_steelseries_mic_led(level: int) -> bytes:
    """level: 0=Off, 1=Low, 2=Medium, 3=High."""
    return bytes([0x00, 0xAE, max(0, min(3, int(level)))])


def build_steelseries_volume_limiter(enabled: bool) -> bytes:
    return bytes([0x00, 0x3A, 0x01 if enabled else 0x00])


def build_steelseries_bt_auto_enable(enabled: bool) -> bytes:
    return bytes([0x00, 0xB2, 0x01 if enabled else 0x00])


def build_steelseries_bt_call_atten(level: int) -> bytes:
    """level: 0=None, 1=-12dB, 2=Mute Game Audio."""
    return bytes([0x00, 0xB3, max(0, min(2, int(level)))])


def build_steelseries_mouse_dpi(dpi: int) -> bytes:
    val = max(100, min(18000, int(dpi)))
    step = max(1, min(180, round(val / 100)))
    return bytes([0x0B, 0x00, 0x01, step])


def build_steelseries_mouse_polling(hz: int) -> bytes:
    code = {1000: 1, 500: 2, 250: 3, 125: 4}.get(int(hz), 1)
    return bytes([0x04, 0x00, code])


def build_steelseries_mouse_sleep(minutes: int) -> bytes:
    return bytes([0x14, 0x00, max(1, min(20, int(minutes)))])


def build_steelseries_mouse_led(pct: int) -> bytes:
    return bytes([0x22, 0x00, max(0, min(100, int(pct)))])


def _pick_ss_node(group: PhysicalHidGroup):
    nodes = group.find_nodes(usage_page=0xFFC0) or group.find_nodes(usage_page=0xFF43) or [
        n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len > 0
    ]
    return nodes[0] if nodes else None


class SteelSeriesControlAdapter(VendorControlAdapter):
    vendor_name = "steelseries"

    def supports(self, device: DeviceInfo, group: Optional[PhysicalHidGroup] = None) -> bool:
        return device.vid == STEELSERIES_VID

    def read_params(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        cached: Mapping[str, Any],
    ) -> list[DeviceParam]:
        if device.category == DeviceCategory.MOUSE:
            return [
                DeviceParam(
                    key="ss_mouse_dpi",
                    label="赛睿鼠标 DPI",
                    section=SECTION_SS,
                    param_type=ParamType.SLIDER,
                    value=int(cached.get("ss_mouse_dpi", 1600)),
                    min_val=100,
                    max_val=18000,
                    step=100,
                    unit=" DPI",
                    presets=[("400", 400), ("800", 800), ("1600", 1600), ("3200", 3200)],
                    readable=False,
                ),
                DeviceParam(
                    key="ss_mouse_polling",
                    label="无线轮询回报率",
                    section=SECTION_SS,
                    param_type=ParamType.CHOICE,
                    value=int(cached.get("ss_mouse_polling", 1000)),
                    choices=[("125 Hz", 125), ("250 Hz", 250), ("500 Hz", 500), ("1000 Hz", 1000)],
                    readable=False,
                ),
                DeviceParam(
                    key="ss_mouse_sleep_min",
                    label="无线休眠时长",
                    section=SECTION_SS,
                    param_type=ParamType.CHOICE,
                    value=int(cached.get("ss_mouse_sleep_min", 5)),
                    choices=[("1 分钟", 1), ("5 分钟", 5), ("10 分钟", 10), ("15 分钟", 15), ("20 分钟", 20)],
                    readable=False,
                ),
                DeviceParam(
                    key="ss_mouse_led_brightness",
                    label="Prism RGB 亮度",
                    section=SECTION_SS,
                    param_type=ParamType.SLIDER,
                    value=int(cached.get("ss_mouse_led_brightness", 80)),
                    min_val=0,
                    max_val=100,
                    step=10,
                    unit="%",
                    presets=[("关闭", 0), ("50%", 50), ("100%", 100)],
                    readable=False,
                ),
            ]

        is_nova = bool(group.find_nodes(usage_page=0xFFC0))
        params: list[DeviceParam] = [
            DeviceParam(
                key="ss_sidetone",
                label="麦克风耳返监听 (Sidetone)",
                section=SECTION_SS,
                param_type=ParamType.CHOICE,
                value=int(cached.get("ss_sidetone", 0)),
                choices=[("关闭", 0), ("低", 33), ("中", 66), ("高", 100)],
                readable=False,
            ),
            DeviceParam(
                key="ss_inactive_min",
                label="无操作自动关机",
                section=SECTION_SS,
                param_type=ParamType.CHOICE,
                value=int(cached.get("ss_inactive_min", 15)),
                choices=[("从不", 0), ("10 分钟", 10), ("15 分钟", 15), ("30 分钟", 30), ("60 分钟", 60)],
                readable=False,
            ),
            DeviceParam(
                key="ss_mic_led_brightness",
                label="麦克风静音指示灯亮度",
                section=SECTION_SS,
                param_type=ParamType.CHOICE,
                value=int(cached.get("ss_mic_led_brightness", 2)),
                choices=[("关闭", 0), ("低", 1), ("中", 2), ("高", 3)],
                readable=False,
            ),
            DeviceParam(
                key="ss_volume_limiter",
                label="听力保护音量限制器",
                section=SECTION_SS,
                param_type=ParamType.TOGGLE,
                value=bool(cached.get("ss_volume_limiter", False)),
                readable=False,
            ),
        ]
        if is_nova:
            params.extend(
                [
                    DeviceParam(
                        key="ss_bt_auto_enable",
                        label="开机自动开启蓝牙",
                        section=SECTION_SS,
                        param_type=ParamType.TOGGLE,
                        value=bool(cached.get("ss_bt_auto_enable", False)),
                        readable=False,
                    ),
                    DeviceParam(
                        key="ss_bt_call_atten",
                        label="蓝牙通话时游戏音频衰减",
                        section=SECTION_SS,
                        param_type=ParamType.CHOICE,
                        value=int(cached.get("ss_bt_call_atten", 1)),
                        choices=[("不衰减", 0), ("衰减 -12dB", 1), ("静音游戏", 2)],
                        readable=False,
                    ),
                ]
            )
        return params

    def apply_param(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        key: str,
        value: Any,
    ) -> ControlResult:
        node = _pick_ss_node(group)
        if node is None:
            return ControlResult(False, key, value, "未找到 SteelSeries 控制接口")
        is_nova = node.usage_page == 0xFFC0
        builders = {
            "ss_sidetone": lambda v: build_steelseries_sidetone(int(v), is_nova),
            "ss_inactive_min": lambda v: build_steelseries_inactive_time(int(v), is_nova),
            "ss_mic_led_brightness": lambda v: build_steelseries_mic_led(int(v)),
            "ss_volume_limiter": lambda v: build_steelseries_volume_limiter(bool(v)),
            "ss_bt_auto_enable": lambda v: build_steelseries_bt_auto_enable(bool(v)),
            "ss_bt_call_atten": lambda v: build_steelseries_bt_call_atten(int(v)),
            "ss_mouse_dpi": lambda v: build_steelseries_mouse_dpi(int(v)),
            "ss_mouse_polling": lambda v: build_steelseries_mouse_polling(int(v)),
            "ss_mouse_sleep_min": lambda v: build_steelseries_mouse_sleep(int(v)),
            "ss_mouse_led_brightness": lambda v: build_steelseries_mouse_led(int(v)),
        }
        builder = builders.get(key)
        if not builder:
            return ControlResult(False, key, value, f"未知 SteelSeries 参数：{key}")
        try:
            with HidConnection(node) as conn:
                ok = conn.write(builder(value))
                return ControlResult(ok, key, value, "已写入 SteelSeries 硬件设置" if ok else "写入失败")
        except Exception as exc:
            return ControlResult(False, key, value, f"SteelSeries 写入异常：{exc}")
