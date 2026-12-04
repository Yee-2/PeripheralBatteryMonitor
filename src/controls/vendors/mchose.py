"""MCHOSE M-HUB 0xFF90 wireless headset control adapter."""

from __future__ import annotations

import time
from typing import Any, Mapping, Optional

from src.backends.base import PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.controls.vendors.base import VendorControlAdapter
from src.models import DeviceInfo

MCHOSE_EQ_CHOICES: list[tuple[str, int]] = [
    ("游戏模式", 0),
    ("FPS 竞技", 1),
    ("音乐模式", 2),
]
SECTION_MCHOSE = "硬件参数 (MCHOSE M-HUB)"


# --- Pure packet builders & parsers ---


def build_mchose_get_eq() -> bytes:
    pkt = bytearray(64)
    pkt[0] = 0x55
    pkt[1] = 0x11
    return bytes(pkt)


def parse_mchose_eq_response(resp: bytes) -> Optional[int]:
    if len(resp) < 3 or resp[0] != 0x55 or resp[1] != 0x11:
        return None
    mode = int(resp[2])
    return mode if 0 <= mode <= 2 else None


def build_mchose_set_eq(mode: int) -> bytes:
    pkt = bytearray(64)
    pkt[0] = 0x55
    pkt[1] = 0x21
    pkt[2] = 0x01
    pkt[3] = max(0, min(2, int(mode)))
    return bytes(pkt)


def build_mchose_get_sidetone() -> bytes:
    pkt = bytearray(64)
    pkt[0], pkt[1] = 0x55, 0x12
    return bytes(pkt)


def parse_mchose_sidetone_response(resp: bytes) -> Optional[bool]:
    if len(resp) < 3 or resp[0] != 0x55 or resp[1] != 0x12:
        return None
    if resp[2] in (0, 1):
        return bool(resp[2])
    return None


def build_mchose_set_sidetone(enabled: bool) -> bytes:
    pkt = bytearray(64)
    pkt[0], pkt[1], pkt[2], pkt[3] = 0x55, 0x22, 0x01, 0x01 if enabled else 0x00
    return bytes(pkt)


def build_mchose_get_surround() -> bytes:
    pkt = bytearray(64)
    pkt[0], pkt[1] = 0x55, 0x13
    return bytes(pkt)


def parse_mchose_surround_response(resp: bytes) -> Optional[bool]:
    if len(resp) < 3 or resp[0] != 0x55 or resp[1] != 0x13:
        return None
    if resp[2] in (0, 1):
        return bool(resp[2])
    return None


def build_mchose_set_surround(enabled: bool) -> bytes:
    pkt = bytearray(64)
    pkt[0], pkt[1], pkt[2], pkt[3] = 0x55, 0x23, 0x01, 0x01 if enabled else 0x00
    return bytes(pkt)


def build_mchose_get_sleep_time() -> bytes:
    pkt = bytearray(64)
    pkt[0], pkt[1] = 0x55, 0x15
    return bytes(pkt)


def parse_mchose_sleep_response(resp: bytes) -> Optional[int]:
    if len(resp) < 3 or resp[0] != 0x55 or resp[1] != 0x15:
        return None
    mins = int(resp[2])
    if mins in (0, 5, 10, 15, 30):
        return mins
    return None


def build_mchose_set_sleep_time(minutes: int) -> bytes:
    pkt = bytearray(64)
    pkt[0], pkt[1], pkt[2], pkt[3] = 0x55, 0x25, 0x01, max(0, min(60, int(minutes)))
    return bytes(pkt)


class MchoseControlAdapter(VendorControlAdapter):
    vendor_name = "mchose"

    def supports(self, device: DeviceInfo, group: Optional[PhysicalHidGroup] = None) -> bool:
        return "MCHOSE M-HUB" in (device.protocol or "") or (device.vid, device.pid) in (
            (0x291D, 0x385D),
            (0x3837, 0x6045),
        )

    def read_params(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        cached: Mapping[str, Any],
    ) -> list[DeviceParam]:
        nodes = group.find_nodes(usage_page=0xFF90, min_out_len=64)
        if not nodes:
            return []

        eq_mode: Optional[int] = None
        sidetone: Optional[bool] = None
        surround: Optional[bool] = None
        sleep_min: Optional[int] = None

        try:
            with HidConnection(nodes[0]) as conn:
                conn.drain(8)
                resp_eq = conn.write_read(
                    build_mchose_get_eq(),
                    timeout_ms=320,
                    match_fn=lambda d: parse_mchose_eq_response(d) is not None,
                )
                eq_mode = parse_mchose_eq_response(resp_eq) if resp_eq else None

                # Safe optional probes (200ms timeout, strict 0x55 cmd match)
                resp_st = conn.write_read(
                    build_mchose_get_sidetone(),
                    timeout_ms=200,
                    match_fn=lambda d: parse_mchose_sidetone_response(d) is not None,
                )
                sidetone = parse_mchose_sidetone_response(resp_st) if resp_st else None

                resp_sr = conn.write_read(
                    build_mchose_get_surround(),
                    timeout_ms=200,
                    match_fn=lambda d: parse_mchose_surround_response(d) is not None,
                )
                surround = parse_mchose_surround_response(resp_sr) if resp_sr else None

                resp_sl = conn.write_read(
                    build_mchose_get_sleep_time(),
                    timeout_ms=200,
                    match_fn=lambda d: parse_mchose_sleep_response(d) is not None,
                )
                sleep_min = parse_mchose_sleep_response(resp_sl) if resp_sl else None
        except Exception:
            pass

        params: list[DeviceParam] = [
            DeviceParam(
                key="mchose_eq_mode",
                label="耳机硬件 EQ 音效模式",
                section=SECTION_MCHOSE,
                param_type=ParamType.CHOICE,
                value=eq_mode if eq_mode is not None else int(cached.get("mchose_eq_mode", 0)),
                choices=MCHOSE_EQ_CHOICES,
                hint="通过 0xFF90 HID 实时切换迈从耳机 DSP 音效",
                readable=eq_mode is not None,
            )
        ]

        if sidetone is not None:
            params.append(
                DeviceParam(
                    key="mchose_sidetone",
                    label="麦克风耳返监听",
                    section=SECTION_MCHOSE,
                    param_type=ParamType.TOGGLE,
                    value=sidetone,
                )
            )
        if surround is not None:
            params.append(
                DeviceParam(
                    key="mchose_surround",
                    label="7.1 虚拟环绕音效",
                    section=SECTION_MCHOSE,
                    param_type=ParamType.TOGGLE,
                    value=surround,
                )
            )
        if sleep_min is not None:
            params.append(
                DeviceParam(
                    key="mchose_sleep_min",
                    label="无音频自动休眠时长",
                    section=SECTION_MCHOSE,
                    param_type=ParamType.CHOICE,
                    value=sleep_min,
                    choices=[("关闭", 0), ("5 分钟", 5), ("10 分钟", 10), ("15 分钟", 15), ("30 分钟", 30)],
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
        nodes = group.find_nodes(usage_page=0xFF90, min_out_len=64)
        if not nodes:
            return ControlResult(False, key, value, "未找到迈从 M-HUB 控制接口")

        try:
            with HidConnection(nodes[0]) as conn:
                conn.drain(8)
                if key == "mchose_eq_mode":
                    mode = max(0, min(2, int(value)))
                    mode_name = dict((v, k) for k, v in MCHOSE_EQ_CHOICES).get(mode, str(mode))
                    if not conn.write(build_mchose_set_eq(mode)):
                        return ControlResult(False, key, value, "发送 EQ 指令失败")
                    time.sleep(0.05)
                    verify = conn.write_read(
                        build_mchose_get_eq(),
                        timeout_ms=350,
                        match_fn=lambda d: parse_mchose_eq_response(d) is not None,
                    )
                    confirmed = parse_mchose_eq_response(verify) if verify else mode
                    return ControlResult(True, key, confirmed if confirmed is not None else mode, f"硬件 EQ 已切换为：{mode_name}")

                if key == "mchose_sidetone":
                    ok = conn.write(build_mchose_set_sidetone(bool(value)))
                    return ControlResult(ok, key, bool(value), "已更新迈从耳返监听" if ok else "耳返监听写入失败")

                if key == "mchose_surround":
                    ok = conn.write(build_mchose_set_surround(bool(value)))
                    return ControlResult(ok, key, bool(value), "已更新环绕声模式" if ok else "环绕声写入失败")

                if key == "mchose_sleep_min":
                    mins = int(value)
                    ok = conn.write(build_mchose_set_sleep_time(mins))
                    return ControlResult(ok, key, mins, "已更新自动休眠时间" if ok else "自动休眠写入失败")
        except Exception as exc:
            return ControlResult(False, key, value, f"迈从指令异常：{exc}")

        return ControlResult(False, key, value, f"未知迈从参数：{key}")
