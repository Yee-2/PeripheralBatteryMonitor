"""Razer 90-byte HID hardware control adapter (DPI, polling, Chroma brightness/effect, idle, low battery)."""

from __future__ import annotations

import time
from typing import Any, Mapping, Optional

from src.backends.base import PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.backends.protocols.razer import RAZER_VID, build_razer_report
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.controls.vendors.base import VendorControlAdapter
from src.models import DeviceCategory, DeviceInfo

RAZER_HYPERPOLLING_PIDS = {0x009B, 0x00B3, 0x00C0}
SECTION_RAZER = "硬件参数 (Razer HID)"


def _strip_rid(raw: bytes) -> Optional[bytes]:
    if len(raw) == 91 and raw[0] == 0x00:
        return raw[1:]
    if len(raw) >= 90:
        return raw[:90]
    return None


# --- Pure packet builders & parsers ---


def build_razer_get_dpi(tx_id: int = 0x1F) -> bytes:
    return build_razer_report(tx_id, 0x04, 0x85, 0x07, [0x01])


def parse_razer_dpi_response(raw: bytes) -> Optional[int]:
    pkt = _strip_rid(raw)
    if pkt is None or pkt[0] != 0x02 or pkt[6] != 0x04 or pkt[7] != 0x85:
        return None
    dpi = (pkt[9] << 8) | pkt[10]
    return int(dpi) if 50 <= dpi <= 36000 else None


def build_razer_set_dpi(tx_id: int, dpi: int) -> bytes:
    clamped = max(100, min(30000, int(dpi)))
    hi, lo = (clamped >> 8) & 0xFF, clamped & 0xFF
    return build_razer_report(tx_id, 0x04, 0x05, 0x07, [0x01, hi, lo, hi, lo, 0x00, 0x00])


def build_razer_get_polling_rate(tx_id: int = 0x1F) -> bytes:
    return build_razer_report(tx_id, 0x00, 0x85, 0x01)


def parse_razer_polling_response(raw: bytes) -> Optional[int]:
    pkt = _strip_rid(raw)
    if pkt is None or pkt[0] != 0x02 or pkt[6] != 0x00 or pkt[7] != 0x85:
        return None
    mapping = {0x01: 1000, 0x02: 500, 0x08: 125, 0x40: 8000, 0x20: 4000, 0x10: 2000}
    return mapping.get(pkt[8])


def build_razer_set_polling_rate(tx_id: int, hz: int) -> bytes:
    interval = {1000: 0x01, 500: 0x02, 125: 0x08, 2000: 0x10, 4000: 0x20, 8000: 0x40}.get(int(hz), 0x01)
    return build_razer_report(tx_id, 0x00, 0x05, 0x01, [interval])


def build_razer_get_brightness(tx_id: int = 0x1F) -> bytes:
    return build_razer_report(tx_id, 0x0F, 0x84, 0x03, [0x01, 0x05])


def parse_razer_brightness_response(raw: bytes) -> Optional[int]:
    pkt = _strip_rid(raw)
    if pkt is None or pkt[0] != 0x02 or pkt[6] != 0x0F or pkt[7] != 0x84:
        return None
    return max(0, min(100, round((pkt[10] * 100) / 255.0)))


def build_razer_set_brightness(tx_id: int, pct: int) -> bytes:
    val = max(0, min(255, round(max(0, min(100, int(pct))) * 255 / 100)))
    return build_razer_report(tx_id, 0x0F, 0x04, 0x03, [0x01, 0x05, val])


def build_razer_set_led_effect(tx_id: int, effect: int) -> bytes:
    """effect: 0=Off, 1=Static Green, 2=Breathing, 3=Spectrum, 4=Static Ice Blue."""
    eff = int(effect)
    if eff == 0:
        return build_razer_report(tx_id, 0x0F, 0x02, 0x06, [0x01, 0x05, 0x00, 0x00, 0x00, 0x00])
    if eff == 2:
        return build_razer_report(tx_id, 0x0F, 0x02, 0x09, [0x01, 0x05, 0x02, 0x01, 0x00, 0x01, 0x00, 0xFF, 0x00])
    if eff == 3:
        return build_razer_report(tx_id, 0x0F, 0x02, 0x06, [0x01, 0x05, 0x03, 0x00, 0x00, 0x00])
    if eff == 4:
        return build_razer_report(tx_id, 0x0F, 0x02, 0x09, [0x01, 0x05, 0x01, 0x00, 0x00, 0x01, 0x38, 0xBD, 0xF8])
    return build_razer_report(tx_id, 0x0F, 0x02, 0x09, [0x01, 0x05, 0x01, 0x00, 0x00, 0x01, 0x00, 0xFF, 0x00])


def build_razer_get_idle_time(tx_id: int = 0x1F) -> bytes:
    return build_razer_report(tx_id, 0x07, 0x83, 0x02)


def parse_razer_idle_response(raw: bytes) -> Optional[int]:
    pkt = _strip_rid(raw)
    if pkt is None or pkt[0] != 0x02 or pkt[6] != 0x07 or pkt[7] != 0x83:
        return None
    secs = (pkt[8] << 8) | pkt[9]
    if 60 <= secs <= 900:
        return max(1, min(15, round(secs / 60.0)))
    return None


def build_razer_set_idle_time(tx_id: int, minutes: int) -> bytes:
    secs = max(60, min(900, int(minutes) * 60))
    return build_razer_report(tx_id, 0x07, 0x03, 0x02, [(secs >> 8) & 0xFF, secs & 0xFF])


def build_razer_get_low_battery_threshold(tx_id: int = 0x1F) -> bytes:
    return build_razer_report(tx_id, 0x07, 0x81, 0x01)


def parse_razer_low_battery_response(raw: bytes) -> Optional[int]:
    pkt = _strip_rid(raw)
    if pkt is None or pkt[0] != 0x02 or pkt[6] != 0x07 or pkt[7] != 0x81:
        return None
    pct = round((pkt[8] * 100) / 255.0)
    return max(5, min(50, pct))


def build_razer_set_low_battery_threshold(tx_id: int, pct: int) -> bytes:
    clamped = max(5, min(50, int(pct)))
    val = max(12, min(128, round(clamped * 255 / 100)))
    return build_razer_report(tx_id, 0x07, 0x01, 0x01, [val])


# --- Live adapter ---


def _pick_razer_node(group: PhysicalHidGroup):
    nodes = sorted([n for n in group.nodes if n.feat_len in (90, 91)], key=lambda n: -n.usage_page)
    return nodes[0] if nodes else None


def _razer_query(conn: HidConnection, feat_len: int, pkt90: bytes) -> Optional[bytes]:
    payload = (b"\x00" + pkt90) if feat_len == 91 else pkt90
    if not conn.set_feature(payload, length=feat_len):
        return None
    time.sleep(0.03)
    return conn.get_feature(0x00, length=feat_len)


class RazerControlAdapter(VendorControlAdapter):
    vendor_name = "razer"

    def supports(self, device: DeviceInfo, group: Optional[PhysicalHidGroup] = None) -> bool:
        return device.vid == RAZER_VID and "Razer" in (device.protocol or "")

    def read_params(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        cached: Mapping[str, Any],
    ) -> list[DeviceParam]:
        node = _pick_razer_node(group)
        if node is None:
            return []

        dpi_val: Optional[int] = None
        hz_val: Optional[int] = None
        br_val: Optional[int] = None
        idle_val: Optional[int] = None
        low_val: Optional[int] = None

        try:
            with HidConnection(node) as conn:
                if device.category == DeviceCategory.MOUSE:
                    r_dpi = _razer_query(conn, node.feat_len, build_razer_get_dpi())
                    dpi_val = parse_razer_dpi_response(r_dpi) if r_dpi else None
                    r_hz = _razer_query(conn, node.feat_len, build_razer_get_polling_rate())
                    hz_val = parse_razer_polling_response(r_hz) if r_hz else None
                r_br = _razer_query(conn, node.feat_len, build_razer_get_brightness())
                br_val = parse_razer_brightness_response(r_br) if r_br else None
                r_idle = _razer_query(conn, node.feat_len, build_razer_get_idle_time())
                idle_val = parse_razer_idle_response(r_idle) if r_idle else None
                r_low = _razer_query(conn, node.feat_len, build_razer_get_low_battery_threshold())
                low_val = parse_razer_low_battery_response(r_low) if r_low else None
        except Exception:
            pass

        params: list[DeviceParam] = []
        if device.category == DeviceCategory.MOUSE:
            params.append(
                DeviceParam(
                    key="razer_dpi",
                    label="雷蛇鼠标 DPI",
                    section=SECTION_RAZER,
                    param_type=ParamType.SLIDER,
                    value=dpi_val if dpi_val is not None else int(cached.get("razer_dpi", 1600)),
                    min_val=400,
                    max_val=26000,
                    step=100,
                    unit=" DPI",
                    presets=[("800", 800), ("1600", 1600), ("3200", 3200), ("6400", 6400)],
                    readable=dpi_val is not None,
                )
            )
            hz_choices = [("125 Hz", 125), ("500 Hz", 500), ("1000 Hz", 1000)]
            if (device.pid or 0) in RAZER_HYPERPOLLING_PIDS or "hyperpolling" in device.name.lower():
                hz_choices.extend([("2000 Hz", 2000), ("4000 Hz", 4000), ("8000 Hz", 8000)])
            params.append(
                DeviceParam(
                    key="razer_polling_rate",
                    label="轮询回报率",
                    section=SECTION_RAZER,
                    param_type=ParamType.CHOICE,
                    value=hz_val if hz_val is not None else int(cached.get("razer_polling_rate", 1000)),
                    choices=hz_choices,
                    readable=hz_val is not None,
                )
            )

        params.extend(
            [
                DeviceParam(
                    key="razer_brightness",
                    label="Chroma 灯光亮度",
                    section=SECTION_RAZER,
                    param_type=ParamType.SLIDER,
                    value=br_val if br_val is not None else int(cached.get("razer_brightness", 80)),
                    min_val=0,
                    max_val=100,
                    step=5,
                    unit="%",
                    presets=[("关闭", 0), ("50%", 50), ("100%", 100)],
                    readable=br_val is not None,
                ),
                DeviceParam(
                    key="razer_led_effect",
                    label="Chroma 灯光效果",
                    section=SECTION_RAZER,
                    param_type=ParamType.CHOICE,
                    value=int(cached.get("razer_led_effect", 3)),
                    choices=[("关闭", 0), ("经典绿常亮", 1), ("呼吸渐变", 2), ("光谱循环", 3), ("冰蓝常亮", 4)],
                    readable=False,
                ),
                DeviceParam(
                    key="razer_idle_min",
                    label="无线空闲休眠时间",
                    section=SECTION_RAZER,
                    param_type=ParamType.CHOICE,
                    value=idle_val if idle_val is not None else int(cached.get("razer_idle_min", 5)),
                    choices=[("1 分钟", 1), ("3 分钟", 3), ("5 分钟", 5), ("10 分钟", 10), ("15 分钟", 15)],
                    readable=idle_val is not None,
                ),
                DeviceParam(
                    key="razer_low_battery_pct",
                    label="低电量节能触发阈值",
                    section=SECTION_RAZER,
                    param_type=ParamType.SLIDER,
                    value=low_val if low_val is not None else int(cached.get("razer_low_battery_pct", 15)),
                    min_val=5,
                    max_val=50,
                    step=5,
                    unit="%",
                    presets=[("10%", 10), ("15%", 15), ("25%", 25)],
                    hint="电量低于此百分比时自动降低灯光功耗",
                    readable=low_val is not None,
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
        node = _pick_razer_node(group)
        if node is None:
            return ControlResult(False, key, value, "未找到 Razer Feature Report 节点")
        builders = {
            "razer_dpi": lambda v: build_razer_set_dpi(0x1F, int(v)),
            "razer_polling_rate": lambda v: build_razer_set_polling_rate(0x1F, int(v)),
            "razer_brightness": lambda v: build_razer_set_brightness(0x1F, int(v)),
            "razer_led_effect": lambda v: build_razer_set_led_effect(0x1F, int(v)),
            "razer_idle_min": lambda v: build_razer_set_idle_time(0x1F, int(v)),
            "razer_low_battery_pct": lambda v: build_razer_set_low_battery_threshold(0x1F, int(v)),
        }
        builder = builders.get(key)
        if not builder:
            return ControlResult(False, key, value, f"未知 Razer 参数：{key}")
        pkt90 = builder(value)
        payload = (b"\x00" + pkt90) if node.feat_len == 91 else pkt90
        try:
            with HidConnection(node) as conn:
                if conn.set_feature(payload, length=node.feat_len):
                    return ControlResult(True, key, value, "已写入 Razer 硬件参数")
                return ControlResult(False, key, value, "Razer 设备未响应写入")
        except Exception as exc:
            return ControlResult(False, key, value, f"Razer 写入失败：{exc}")
