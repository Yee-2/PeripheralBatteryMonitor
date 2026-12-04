"""HyperX Cloud Alpha / II / III / Flight wireless headset control adapter."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from src.backends.base import PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.backends.protocols.hyperx import (
    HYPERX_HP_VID,
    HYPERX_KINGSTON_VID,
    parse_cloud_alpha_reply,
)
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.controls.vendors.base import VendorControlAdapter
from src.models import DeviceInfo

SECTION_HYPERX = "硬件参数 (HyperX)"


# --- Pure packet builders ---


def build_hyperx_alpha_sidetone(enabled: bool) -> bytes:
    pkt = bytearray(31)
    pkt[0], pkt[1], pkt[2], pkt[3] = 0x21, 0xBB, 0x10, 0x01 if enabled else 0x00
    return bytes(pkt)


def build_hyperx_alpha_inactive(minutes: int) -> bytes:
    pkt = bytearray(31)
    pkt[0], pkt[1], pkt[2], pkt[3] = 0x21, 0xBB, 0x12, max(0, min(90, int(minutes)))
    return bytes(pkt)


def build_hyperx_alpha_voice_prompt(enabled: bool) -> bytes:
    pkt = bytearray(31)
    pkt[0], pkt[1], pkt[2], pkt[3] = 0x21, 0xBB, 0x13, 0x01 if enabled else 0x00
    return bytes(pkt)


def build_hyperx_alpha_mic_mute(muted: bool) -> bytes:
    pkt = bytearray(31)
    pkt[0], pkt[1], pkt[2], pkt[3] = 0x21, 0xBB, 0x14, 0x01 if muted else 0x00
    return bytes(pkt)


def _pick_hyperx_node(group: PhysicalHidGroup):
    nodes = [n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len >= 20]
    return nodes[0] if nodes else None


class HyperxControlAdapter(VendorControlAdapter):
    vendor_name = "hyperx"

    def supports(self, device: DeviceInfo, group: Optional[PhysicalHidGroup] = None) -> bool:
        return device.vid in (HYPERX_HP_VID, HYPERX_KINGSTON_VID) and (
            "HyperX" in (device.protocol or "") or "hyperx" in device.brand.lower()
        )

    def read_params(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        cached: Mapping[str, Any],
    ) -> list[DeviceParam]:
        node = _pick_hyperx_node(group)
        if node is None:
            return []

        sidetone_val: Optional[bool] = None
        voice_val: Optional[bool] = None
        inactive_val: Optional[int] = None
        mic_mute_val: Optional[bool] = None
        size = max(31, node.out_len or 31)

        try:
            with HidConnection(node) as conn:
                conn.drain(6)
                r_st = conn.write_read(bytes([0x21, 0xBB, 0x05]) + bytes(size - 3), timeout_ms=220)
                st_raw = parse_cloud_alpha_reply(r_st, 0x05) if r_st else None
                if st_raw is not None:
                    sidetone_val = st_raw == 1

                r_vp = conn.write_read(bytes([0x21, 0xBB, 0x07]) + bytes(size - 3), timeout_ms=220)
                vp_raw = parse_cloud_alpha_reply(r_vp, 0x07) if r_vp else None
                if vp_raw is not None:
                    voice_val = vp_raw == 1

                r_in = conn.write_read(bytes([0x21, 0xBB, 0x06]) + bytes(size - 3), timeout_ms=220)
                in_raw = parse_cloud_alpha_reply(r_in, 0x06) if r_in else None
                if in_raw is not None and in_raw <= 90:
                    inactive_val = in_raw

                r_mm = conn.write_read(bytes([0x21, 0xBB, 0x08]) + bytes(size - 3), timeout_ms=220)
                mm_raw = parse_cloud_alpha_reply(r_mm, 0x08) if r_mm else None
                if mm_raw is not None:
                    mic_mute_val = mm_raw == 1
        except Exception:
            pass

        params: list[DeviceParam] = [
            DeviceParam(
                key="hx_sidetone",
                label="麦克风耳返监听 (Sidetone)",
                section=SECTION_HYPERX,
                param_type=ParamType.TOGGLE,
                value=sidetone_val if sidetone_val is not None else bool(cached.get("hx_sidetone", False)),
                readable=sidetone_val is not None,
            ),
            DeviceParam(
                key="hx_voice_prompt",
                label="耳机语音提示音",
                section=SECTION_HYPERX,
                param_type=ParamType.TOGGLE,
                value=voice_val if voice_val is not None else bool(cached.get("hx_voice_prompt", True)),
                readable=voice_val is not None,
            ),
            DeviceParam(
                key="hx_inactive_min",
                label="无操作自动关机",
                section=SECTION_HYPERX,
                param_type=ParamType.CHOICE,
                value=inactive_val if inactive_val is not None else int(cached.get("hx_inactive_min", 20)),
                choices=[("从不", 0), ("10 分钟", 10), ("20 分钟", 20), ("30 分钟", 30)],
                readable=inactive_val is not None,
            ),
        ]
        if mic_mute_val is not None or "alpha" in device.name.lower() or "iii" in device.name.lower():
            params.append(
                DeviceParam(
                    key="hx_mic_mute",
                    label="耳机硬件麦克风静音",
                    section=SECTION_HYPERX,
                    param_type=ParamType.TOGGLE,
                    value=mic_mute_val if mic_mute_val is not None else bool(cached.get("hx_mic_mute", False)),
                    readable=mic_mute_val is not None,
                )
            )
        return params

    def apply_param(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        key: str,
        value: Any,
    ) -> ControlResult:
        node = _pick_hyperx_node(group)
        if node is None:
            return ControlResult(False, key, value, "未找到 HyperX 控制接口")
        builders = {
            "hx_sidetone": lambda v: build_hyperx_alpha_sidetone(bool(v)),
            "hx_voice_prompt": lambda v: build_hyperx_alpha_voice_prompt(bool(v)),
            "hx_inactive_min": lambda v: build_hyperx_alpha_inactive(int(v)),
            "hx_mic_mute": lambda v: build_hyperx_alpha_mic_mute(bool(v)),
        }
        builder = builders.get(key)
        if not builder:
            return ControlResult(False, key, value, f"未知 HyperX 参数：{key}")
        try:
            with HidConnection(node) as conn:
                ok = conn.write(builder(value))
                return ControlResult(ok, key, value, "已写入 HyperX 耳机设置" if ok else "写入失败")
        except Exception as exc:
            return ControlResult(False, key, value, f"HyperX 写入异常：{exc}")
