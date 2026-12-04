"""ASUS ROG wireless mouse & keyboard control adapter."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from src.backends.base import PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.backends.protocols.asus_rog import ASUS_VID
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.controls.vendors.base import VendorControlAdapter
from src.models import DeviceCategory, DeviceInfo

SECTION_ROG = "硬件参数 (ASUS ROG)"


# --- Pure packet builders ---


def build_asus_rog_set_dpi(dpi: int, report_len: int = 65) -> bytes:
    """Build ASUS ROG 65-byte DPI packet ([0x00, 0x51, 0x31, 0x00, 0x00, step, ...])."""
    clamped = max(100, min(36000, int(dpi)))
    step_val = max(0, min(720, (clamped - 50) // 50))
    pkt = bytearray(max(65, report_len))
    pkt[0], pkt[1], pkt[2], pkt[3], pkt[4] = 0x00, 0x51, 0x31, 0x00, 0x00
    pkt[5] = step_val & 0xFF
    pkt[6] = (step_val >> 8) & 0xFF
    return bytes(pkt)


def build_asus_rog_set_polling_rate(hz: int, report_len: int = 65) -> bytes:
    code = {125: 0x00, 250: 0x01, 500: 0x02, 1000: 0x03}.get(int(hz), 0x03)
    pkt = bytearray(max(65, report_len))
    pkt[0], pkt[1], pkt[2], pkt[3], pkt[4], pkt[5] = 0x00, 0x51, 0x31, 0x04, 0x00, code
    return bytes(pkt)


def build_asus_rog_set_sleep_time(minutes: int, report_len: int = 65) -> bytes:
    code = {0: 0xFF, 1: 0x00, 2: 0x01, 3: 0x02, 5: 0x03, 10: 0x04}.get(int(minutes), 0x03)
    pkt = bytearray(max(65, report_len))
    pkt[0], pkt[1], pkt[2], pkt[3], pkt[4], pkt[5] = 0x00, 0x51, 0x37, 0x00, 0x00, code
    return bytes(pkt)


def build_asus_rog_set_lod(lod_level: int, report_len: int = 65) -> bytes:
    """lod_level: 1=Low (1mm), 2=High (2mm)."""
    pkt = bytearray(max(65, report_len))
    pkt[0], pkt[1], pkt[2], pkt[3], pkt[4], pkt[5] = 0x00, 0x51, 0x31, 0x06, 0x00, 0x01 if int(lod_level) >= 2 else 0x00
    return bytes(pkt)


def build_asus_rog_set_brightness(pct: int, report_len: int = 65) -> bytes:
    lvl = max(0, min(4, round(max(0, min(100, int(pct))) / 25)))
    pkt = bytearray(max(65, report_len))
    pkt[0], pkt[1], pkt[2], pkt[3], pkt[4], pkt[5] = 0x00, 0x51, 0x28, 0x00, 0x00, lvl
    return bytes(pkt)


def build_asus_rog_commit(report_len: int = 65) -> bytes:
    pkt = bytearray(max(65, report_len))
    pkt[0], pkt[1], pkt[2] = 0x00, 0x50, 0x55
    return bytes(pkt)


def _pick_rog_node(group: PhysicalHidGroup):
    nodes = sorted(
        [n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len >= 64 and n.in_len >= 64],
        key=lambda n: (n.interface_num if n.interface_num is not None else 99),
    )
    return nodes[0] if nodes else None


class AsusRogControlAdapter(VendorControlAdapter):
    vendor_name = "asus_rog"

    def supports(self, device: DeviceInfo, group: Optional[PhysicalHidGroup] = None) -> bool:
        return device.vid == ASUS_VID

    def read_params(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        cached: Mapping[str, Any],
    ) -> list[DeviceParam]:
        node = _pick_rog_node(group)
        if node is None:
            return []

        params: list[DeviceParam] = []
        if device.category == DeviceCategory.MOUSE:
            params.extend(
                [
                    DeviceParam(
                        key="rog_dpi",
                        label="ROG 鼠标 DPI",
                        section=SECTION_ROG,
                        param_type=ParamType.SLIDER,
                        value=int(cached.get("rog_dpi", 1600)),
                        min_val=100,
                        max_val=36000,
                        step=100,
                        unit=" DPI",
                        presets=[("800", 800), ("1600", 1600), ("3200", 3200), ("6400", 6400)],
                        readable=False,
                    ),
                    DeviceParam(
                        key="rog_lod",
                        label="LOD 静默响应高度",
                        section=SECTION_ROG,
                        param_type=ParamType.CHOICE,
                        value=int(cached.get("rog_lod", 1)),
                        choices=[("低 (1 mm)", 1), ("高 (2 mm)", 2)],
                        readable=False,
                    ),
                ]
            )

        params.extend(
            [
                DeviceParam(
                    key="rog_polling_rate",
                    label="轮询回报率",
                    section=SECTION_ROG,
                    param_type=ParamType.CHOICE,
                    value=int(cached.get("rog_polling_rate", 1000)),
                    choices=[("125 Hz", 125), ("250 Hz", 250), ("500 Hz", 500), ("1000 Hz", 1000)],
                    readable=False,
                ),
                DeviceParam(
                    key="rog_sleep_min",
                    label="无线节能休眠时间",
                    section=SECTION_ROG,
                    param_type=ParamType.CHOICE,
                    value=int(cached.get("rog_sleep_min", 5)),
                    choices=[("从不", 0), ("1 分钟", 1), ("3 分钟", 3), ("5 分钟", 5), ("10 分钟", 10)],
                    readable=False,
                ),
                DeviceParam(
                    key="rog_brightness",
                    label="Aura RGB 灯光亮度",
                    section=SECTION_ROG,
                    param_type=ParamType.SLIDER,
                    value=int(cached.get("rog_brightness", 75)),
                    min_val=0,
                    max_val=100,
                    step=25,
                    unit="%",
                    presets=[("关闭", 0), ("50%", 50), ("100%", 100)],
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
        node = _pick_rog_node(group)
        if node is None:
            return ControlResult(False, key, value, "未找到 ASUS ROG 控制接口")
        builders = {
            "rog_dpi": lambda v: build_asus_rog_set_dpi(int(v), node.out_len),
            "rog_polling_rate": lambda v: build_asus_rog_set_polling_rate(int(v), node.out_len),
            "rog_sleep_min": lambda v: build_asus_rog_set_sleep_time(int(v), node.out_len),
            "rog_lod": lambda v: build_asus_rog_set_lod(int(v), node.out_len),
            "rog_brightness": lambda v: build_asus_rog_set_brightness(int(v), node.out_len),
        }
        builder = builders.get(key)
        if not builder:
            return ControlResult(False, key, value, f"未知 ROG 参数：{key}")
        try:
            with HidConnection(node) as conn:
                conn.drain(4)
                if not conn.write(builder(value)):
                    return ControlResult(False, key, value, "ROG 参数发送失败")
                conn.write(build_asus_rog_commit(node.out_len))
                return ControlResult(True, key, value, "已写入 ASUS ROG 硬件参数")
        except Exception as exc:
            return ControlResult(False, key, value, f"ROG 写入异常：{exc}")
