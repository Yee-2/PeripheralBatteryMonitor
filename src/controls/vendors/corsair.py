"""Corsair VOID / HS80 / Virtuoso / Bragi & Slipstream hardware control adapter."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from src.backends.base import PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.backends.protocols.corsair import (
    CORSAIR_VID,
    build_bragi_read_prop,
    parse_bragi_prop_reply,
)
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.controls.vendors.base import VendorControlAdapter
from src.models import DeviceCategory, DeviceInfo

SECTION_CORSAIR = "硬件参数 (Corsair HID)"

BRAGI_PROP_BRIGHTNESS = 0x05
BRAGI_PROP_POLLING_RATE = 0x06
BRAGI_PROP_IDLE_ENABLED = 0x24
BRAGI_PROP_IDLE_TIMEOUT_MS = 0x25
BRAGI_PROP_VOICE_PROMPT = 0x37
BRAGI_PROP_SIDETONE = 0x3E
BRAGI_PROP_DPI = 0x1E


# --- Pure packet builders ---


def build_bragi_set_prop(
    target: int,
    prop_id: int,
    val: int,
    report_id: int = 0x02,
    size: int = 64,
) -> bytes:
    """Build Corsair Bragi SET property command (cmd=0x01)."""
    pkt = bytearray(max(64, size))
    pkt[0] = report_id
    pkt[1] = target
    pkt[2] = 0x01  # BRAGI_SET
    pkt[3] = prop_id & 0xFF
    pkt[4:8] = int(val).to_bytes(4, "little", signed=False)
    return bytes(pkt)


def build_void_sidetone(pct: int) -> bytes:
    mapped = max(200, min(255, round(200 + max(0, min(100, int(pct))) * 55 / 100)))
    return bytes([0xFF, 0x0B, 0x00, 0xFF, 0x04, 0x0E, 0xFF, 0x05, 0x01, 0x04, 0x00, mapped])


def build_void_voice_prompt(enabled: bool) -> bytes:
    return bytes([0xC9, 0x67, 0x01 if enabled else 0x00])


def _is_bragi_group(group: PhysicalHidGroup) -> bool:
    return bool(group.find_nodes(usage_page=0xFF42))


def _pick_corsair_node(group: PhysicalHidGroup):
    nodes = group.find_nodes(usage_page=0xFF42) or group.find_nodes(usage_page=0xFFC5) or group.find_nodes(interface_num=3)
    return nodes[0] if nodes else None


class CorsairControlAdapter(VendorControlAdapter):
    vendor_name = "corsair"

    def supports(self, device: DeviceInfo, group: Optional[PhysicalHidGroup] = None) -> bool:
        return device.vid == CORSAIR_VID

    def read_params(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        cached: Mapping[str, Any],
    ) -> list[DeviceParam]:
        node = _pick_corsair_node(group)
        if node is None:
            return []

        is_bragi = _is_bragi_group(group)
        sidetone_val: Optional[int] = None
        sleep_en: Optional[bool] = None
        sleep_min: Optional[int] = None
        voice_en: Optional[bool] = None
        brightness_val: Optional[int] = None
        dpi_val: Optional[int] = None
        hz_val: Optional[int] = None

        if is_bragi:
            try:
                with HidConnection(node) as conn:
                    conn.drain(8)
                    target = 0x09 if device.category == DeviceCategory.HEADSET else 0x08

                    def _get_prop(pid: int) -> Optional[int]:
                        req = build_bragi_read_prop(target, pid, size=max(64, node.out_len or 64))
                        resp = conn.write_read(
                            req,
                            timeout_ms=240,
                            match_fn=lambda d: len(d) >= 8 and d[0] == 0x01 and d[2] == 0x02,
                        )
                        return parse_bragi_prop_reply(resp) if resp else None

                    if device.category == DeviceCategory.HEADSET:
                        st = _get_prop(BRAGI_PROP_SIDETONE)
                        if st is not None and st <= 1000:
                            sidetone_val = max(0, min(100, round(st / 10.0)))
                        vp = _get_prop(BRAGI_PROP_VOICE_PROMPT)
                        if vp is not None:
                            voice_en = vp != 0
                    else:
                        d_raw = _get_prop(BRAGI_PROP_DPI)
                        if d_raw is not None and 100 <= d_raw <= 30000:
                            dpi_val = int(d_raw)
                        p_raw = _get_prop(BRAGI_PROP_POLLING_RATE)
                        if p_raw in (1, 2, 3, 4, 5):
                            hz_val = {1: 125, 2: 250, 3: 500, 4: 1000, 5: 2000}[p_raw]

                    ie = _get_prop(BRAGI_PROP_IDLE_ENABLED)
                    if ie is not None:
                        sleep_en = ie != 0
                    it = _get_prop(BRAGI_PROP_IDLE_TIMEOUT_MS)
                    if it is not None and it >= 60000:
                        sleep_min = max(5, min(30, round(it / 60000.0)))
                    br = _get_prop(BRAGI_PROP_BRIGHTNESS)
                    if br is not None and br <= 1000:
                        brightness_val = max(0, min(100, round(br / 10.0)))
            except Exception:
                pass

        params: list[DeviceParam] = []
        if device.category == DeviceCategory.MOUSE:
            params.extend(
                [
                    DeviceParam(
                        key="corsair_dpi",
                        label="海盗船鼠标 DPI",
                        section=SECTION_CORSAIR,
                        param_type=ParamType.SLIDER,
                        value=dpi_val if dpi_val is not None else int(cached.get("corsair_dpi", 1600)),
                        min_val=100,
                        max_val=26000,
                        step=100,
                        unit=" DPI",
                        presets=[("800", 800), ("1600", 1600), ("3200", 3200)],
                        readable=dpi_val is not None,
                    ),
                    DeviceParam(
                        key="corsair_polling_rate",
                        label="轮询回报率",
                        section=SECTION_CORSAIR,
                        param_type=ParamType.CHOICE,
                        value=hz_val if hz_val is not None else int(cached.get("corsair_polling_rate", 1000)),
                        choices=[("125 Hz", 125), ("250 Hz", 250), ("500 Hz", 500), ("1000 Hz", 1000), ("2000 Hz", 2000)],
                        readable=hz_val is not None,
                    ),
                ]
            )
        else:
            params.extend(
                [
                    DeviceParam(
                        key="corsair_sidetone",
                        label="麦克风耳返监听 (Sidetone)",
                        section=SECTION_CORSAIR,
                        param_type=ParamType.SLIDER,
                        value=sidetone_val if sidetone_val is not None else int(cached.get("corsair_sidetone", 0)),
                        min_val=0,
                        max_val=100,
                        step=10,
                        unit="%",
                        presets=[("关闭", 0), ("50%", 50), ("100%", 100)],
                        readable=sidetone_val is not None,
                    ),
                    DeviceParam(
                        key="corsair_voice_prompt",
                        label="耳机语音提示音",
                        section=SECTION_CORSAIR,
                        param_type=ParamType.TOGGLE,
                        value=voice_en if voice_en is not None else bool(cached.get("corsair_voice_prompt", True)),
                        readable=voice_en is not None,
                    ),
                ]
            )

        params.extend(
            [
                DeviceParam(
                    key="corsair_auto_sleep",
                    label="无线自动休眠开关",
                    section=SECTION_CORSAIR,
                    param_type=ParamType.TOGGLE,
                    value=sleep_en if sleep_en is not None else bool(cached.get("corsair_auto_sleep", True)),
                    readable=sleep_en is not None,
                ),
                DeviceParam(
                    key="corsair_sleep_min",
                    label="自动休眠时长",
                    section=SECTION_CORSAIR,
                    param_type=ParamType.CHOICE,
                    value=sleep_min if sleep_min is not None else int(cached.get("corsair_sleep_min", 10)),
                    choices=[("5 分钟", 5), ("10 分钟", 10), ("15 分钟", 15), ("30 分钟", 30)],
                    readable=sleep_min is not None,
                ),
                DeviceParam(
                    key="corsair_brightness",
                    label="iCUE 灯光亮度",
                    section=SECTION_CORSAIR,
                    param_type=ParamType.SLIDER,
                    value=brightness_val if brightness_val is not None else int(cached.get("corsair_brightness", 80)),
                    min_val=0,
                    max_val=100,
                    step=10,
                    unit="%",
                    presets=[("关闭", 0), ("50%", 50), ("100%", 100)],
                    readable=brightness_val is not None,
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
        node = _pick_corsair_node(group)
        if node is None:
            return ControlResult(False, key, value, "未找到 Corsair 控制接口")
        is_bragi = _is_bragi_group(group)
        target = 0x09 if device.category == DeviceCategory.HEADSET else 0x08
        sz = max(64, node.out_len or 64)

        try:
            with HidConnection(node) as conn:
                conn.drain(6)
                if not is_bragi:
                    if key == "corsair_sidetone":
                        ok = conn.write(build_void_sidetone(int(value)))
                        return ControlResult(ok, key, value, "已写入 Corsair 耳返设置" if ok else "写入失败")
                    if key == "corsair_voice_prompt":
                        ok = conn.write(build_void_voice_prompt(bool(value)))
                        return ControlResult(ok, key, value, "已写入 Corsair 语音提示设置" if ok else "写入失败")
                    return ControlResult(False, key, value, "当前 VOID 型号仅支持耳返与语音提示音写入")

                if key == "corsair_sidetone":
                    pkt = build_bragi_set_prop(target, BRAGI_PROP_SIDETONE, int(value) * 10, size=sz)
                elif key == "corsair_voice_prompt":
                    pkt = build_bragi_set_prop(target, BRAGI_PROP_VOICE_PROMPT, 1 if value else 0, size=sz)
                elif key == "corsair_auto_sleep":
                    pkt = build_bragi_set_prop(target, BRAGI_PROP_IDLE_ENABLED, 1 if value else 0, size=sz)
                elif key == "corsair_sleep_min":
                    pkt = build_bragi_set_prop(target, BRAGI_PROP_IDLE_TIMEOUT_MS, int(value) * 60000, size=sz)
                elif key == "corsair_brightness":
                    pkt = build_bragi_set_prop(target, BRAGI_PROP_BRIGHTNESS, int(value) * 10, size=sz)
                elif key == "corsair_dpi":
                    pkt = build_bragi_set_prop(target, BRAGI_PROP_DPI, int(value), size=sz)
                elif key == "corsair_polling_rate":
                    code = {125: 1, 250: 2, 500: 3, 1000: 4, 2000: 5}.get(int(value), 4)
                    pkt = build_bragi_set_prop(target, BRAGI_PROP_POLLING_RATE, code, size=sz)
                else:
                    return ControlResult(False, key, value, f"未知 Corsair 参数：{key}")
                ok = conn.write(pkt)
                return ControlResult(ok, key, value, "已写入 Corsair 硬件参数" if ok else "Corsair 写入失败")
        except Exception as exc:
            return ControlResult(False, key, value, f"Corsair 写入异常：{exc}")
