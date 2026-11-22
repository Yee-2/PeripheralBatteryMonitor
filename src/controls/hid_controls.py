"""Hardware HID parameter read/write helpers for Logitech, MCHOSE, Razer, SteelSeries, Corsair, and HyperX."""

from __future__ import annotations

import time
from typing import Optional

from src.backends.base import PhysicalHidGroup
from src.backends.hid_transport import (
    HidConnection,
    enumerate_hid_devices,
    group_hid_nodes,
)
from src.backends.protocols.logitech import (
    LOGITECH_VID,
    _hidpp_xfer,
    build_hidpp_long,
)
from src.backends.protocols.razer import RAZER_VID, build_razer_report
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.models import ConnectionType, DeviceCategory, DeviceInfo

FEAT_ADJUSTABLE_DPI = 0x2201
FEAT_REPORT_RATE = 0x8060

MCHOSE_EQ_CHOICES: list[tuple[str, int]] = [
    ("游戏模式", 0),
    ("FPS 竞技", 1),
    ("音乐模式", 2),
]


# --- Pure packet builders & parsers (unit-testable) ---


def parse_logi_dpi_list(resp: bytes) -> tuple[int, int, int]:
    """Parse HID++ 2.0 0x2201 getSensorDpiList response -> (min_dpi, max_dpi, step)."""
    if len(resp) < 9:
        return 400, 16000, 50
    words: list[int] = []
    for i in range(5, len(resp) - 1, 2):
        w = (resp[i] << 8) | resp[i + 1]
        if w == 0:
            break
        words.append(w)

    step = 50
    dpis: list[int] = []
    for w in words:
        if w >= 0xE000:
            step = max(1, w - 0xE000)
        else:
            dpis.append(w)
    if not dpis:
        return 400, 16000, step
    return min(dpis), max(dpis), step


def parse_logi_current_dpi(resp: bytes) -> Optional[int]:
    """Parse HID++ 2.0 0x2201 getSensorDpi response -> current DPI."""
    if len(resp) < 7:
        return None
    dpi = (resp[5] << 8) | resp[6]
    if 50 <= dpi <= 45000:
        return int(dpi)
    return None


def build_logi_set_dpi(dev_idx: int, fidx: int, dpi: int) -> bytes:
    """Build HID++ 2.0 0x2201 fn=3 setSensorDpi command."""
    clamped = max(100, min(32000, int(dpi)))
    return build_hidpp_long(
        dev_idx,
        fidx,
        0x03,
        [0x00, (clamped >> 8) & 0xFF, clamped & 0xFF],
    )


def parse_logi_report_rate_mask(mask: int) -> list[int]:
    """Decode HID++ 0x8060 bitmask (bit i = interval (i+1) ms) into sorted Hz list."""
    rates: list[int] = []
    for bit, hz in ((0, 1000), (1, 500), (3, 250), (7, 125)):
        if mask & (1 << bit):
            rates.append(hz)
    return rates or [125, 250, 500, 1000]


def build_logi_set_report_rate(dev_idx: int, fidx: int, hz: int) -> bytes:
    """Build HID++ 2.0 0x8060 fn=2 setReportRate command."""
    interval_ms = {1000: 1, 500: 2, 250: 4, 125: 8}.get(int(hz), max(1, min(8, round(1000 / max(125, int(hz))))))
    return build_hidpp_long(dev_idx, fidx, 0x02, [interval_ms])


def build_mchose_get_eq() -> bytes:
    pkt = bytearray(64)
    pkt[0] = 0x55
    pkt[1] = 0x11
    return bytes(pkt)


def parse_mchose_eq_response(resp: bytes) -> Optional[int]:
    if len(resp) < 3 or resp[0] != 0x55 or resp[1] != 0x11:
        return None
    mode = int(resp[2])
    if 0 <= mode <= 2:
        return mode
    return None


def build_mchose_set_eq(mode: int) -> bytes:
    pkt = bytearray(64)
    pkt[0] = 0x55
    pkt[1] = 0x21
    pkt[2] = 0x01
    pkt[3] = max(0, min(2, int(mode)))
    return bytes(pkt)


def build_razer_set_dpi(tx_id: int, dpi: int) -> bytes:
    clamped = max(100, min(30000, int(dpi)))
    hi, lo = (clamped >> 8) & 0xFF, clamped & 0xFF
    return build_razer_report(tx_id, 0x04, 0x05, 0x07, [0x01, hi, lo, hi, lo, 0x00, 0x00])


def build_razer_set_polling_rate(tx_id: int, hz: int) -> bytes:
    interval = {1000: 0x01, 500: 0x02, 125: 0x08}.get(int(hz), 0x01)
    return build_razer_report(tx_id, 0x00, 0x05, 0x01, [interval])


def build_razer_set_brightness(tx_id: int, pct: int) -> bytes:
    val = max(0, min(255, round(max(0, min(100, int(pct))) * 255 / 100)))
    return build_razer_report(tx_id, 0x0F, 0x04, 0x03, [0x01, 0x05, val])


def build_razer_set_idle_time(tx_id: int, minutes: int) -> bytes:
    secs = max(60, min(900, int(minutes) * 60))
    return build_razer_report(tx_id, 0x07, 0x03, 0x02, [(secs >> 8) & 0xFF, secs & 0xFF])


def build_steelseries_sidetone(level_pct: int, is_nova: bool = True) -> bytes:
    pct = max(0, min(100, int(level_pct)))
    mapped = 0 if pct < 15 else (1 if pct < 45 else (2 if pct < 80 else 3))
    return bytes([0x00, 0x39, mapped]) if is_nova else bytes([0x06, 0x35, 0x01 if mapped else 0x00, 0x00, mapped * 6])


def build_steelseries_inactive_time(minutes: int, is_nova: bool = True) -> bytes:
    mins = max(0, min(90, int(minutes)))
    return bytes([0x00, 0xA3, mins]) if is_nova else bytes([0x06, 0x51, mins])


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


# --- Live HID query/write adapters ---


def _find_matching_hid_group(device: DeviceInfo) -> Optional[PhysicalHidGroup]:
    groups = group_hid_nodes(enumerate_hid_devices())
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


def _logi_query_fidx(conn: HidConnection, dev_idx: int, feat_id: int) -> Optional[int]:
    req = build_hidpp_long(dev_idx, 0x00, 0x00, [(feat_id >> 8) & 0xFF, feat_id & 0xFF])
    resp = _hidpp_xfer(conn, req, dev_idx, expected_feat=0x00, timeout_ms=350)
    if resp and len(resp) >= 5 and resp[4] != 0:
        return int(resp[4])
    return None


def _read_logitech_params(device: DeviceInfo, group: PhysicalHidGroup) -> list[DeviceParam]:
    vendor_nodes = group.find_nodes(usage_page=0xFF00)
    node = next((n for n in vendor_nodes if n.out_len == 20 or n.in_len == 20 or n.usage == 0x0002), None)
    if node is None:
        return []
    dev_idx = int(device.extra.get("slot", 1))
    params: list[DeviceParam] = []

    try:
        with HidConnection(node) as conn:
            conn.drain(8)
            f_dpi = _logi_query_fidx(conn, dev_idx, FEAT_ADJUSTABLE_DPI)
            if f_dpi:
                r_list = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_dpi, 0x01, [0]), dev_idx, expected_feat=f_dpi, timeout_ms=350)
                r_cur = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_dpi, 0x02, [0]), dev_idx, expected_feat=f_dpi, timeout_ms=350)
                cur_dpi = parse_logi_current_dpi(r_cur) if r_cur else None
                min_d, max_d, step_d = parse_logi_dpi_list(r_list) if r_list else (400, 16000, 50)
                if cur_dpi is not None:
                    params.append(
                        DeviceParam(
                            key="logi_dpi",
                            label="鼠标硬件 DPI",
                            section="硬件参数 (Logitech HID++)",
                            param_type=ParamType.SLIDER,
                            value=cur_dpi,
                            min_val=min_d,
                            max_val=max_d,
                            step=step_d,
                            unit=" DPI",
                            presets=[("400", 400), ("800", 800), ("1600", 1600), ("2400", 2400), ("3200", 3200)],
                            hint="直接写入罗技板载传感器，即时生效",
                        )
                    )

            f_rr = _logi_query_fidx(conn, dev_idx, FEAT_REPORT_RATE)
            if f_rr:
                r_mask = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_rr, 0x00), dev_idx, expected_feat=f_rr, timeout_ms=350)
                r_cur_rr = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_rr, 0x01), dev_idx, expected_feat=f_rr, timeout_ms=350)
                mask = r_mask[4] if (r_mask and len(r_mask) >= 5) else 0x8B
                supported = parse_logi_report_rate_mask(mask)
                cur_interval = r_cur_rr[4] if (r_cur_rr and len(r_cur_rr) >= 5 and r_cur_rr[4] > 0) else 1
                cur_hz = round(1000 / cur_interval)
                # Snap to nearest supported choice
                if cur_hz not in supported:
                    cur_hz = min(supported, key=lambda x: abs(x - cur_hz))
                params.append(
                    DeviceParam(
                        key="logi_report_rate",
                        label="无线轮询回报率",
                        section="硬件参数 (Logitech HID++)",
                        param_type=ParamType.CHOICE,
                        value=cur_hz,
                        choices=[(f"{hz} Hz", hz) for hz in sorted(supported)],
                        hint="高回报率更跟手，125~500 Hz 更省电",
                    )
                )
    except Exception:
        pass
    return params


def _apply_logitech_param(device: DeviceInfo, group: PhysicalHidGroup, key: str, value) -> ControlResult:
    vendor_nodes = group.find_nodes(usage_page=0xFF00)
    node = next((n for n in vendor_nodes if n.out_len == 20 or n.in_len == 20 or n.usage == 0x0002), None)
    if node is None:
        return ControlResult(False, key, value, "未找到罗技 HID++ 通信节点")
    dev_idx = int(device.extra.get("slot", 1))

    try:
        with HidConnection(node) as conn:
            conn.drain(8)
            if key == "logi_dpi":
                f_dpi = _logi_query_fidx(conn, dev_idx, FEAT_ADJUSTABLE_DPI)
                if not f_dpi:
                    return ControlResult(False, key, value, "该设备不支持可调 DPI 特性")
                dpi = max(100, min(32000, int(value)))
                resp = _hidpp_xfer(conn, build_logi_set_dpi(dev_idx, f_dpi, dpi), dev_idx, expected_feat=f_dpi, timeout_ms=450)
                if resp is not None:
                    return ControlResult(True, key, dpi, f"硬件 DPI 已设置为 {dpi}")
                return ControlResult(False, key, value, "设备未确认 DPI 写入（可能处于休眠）")

            if key == "logi_report_rate":
                f_rr = _logi_query_fidx(conn, dev_idx, FEAT_REPORT_RATE)
                if not f_rr:
                    return ControlResult(False, key, value, "该设备不支持回报率调节")
                hz = int(value)
                resp = _hidpp_xfer(conn, build_logi_set_report_rate(dev_idx, f_rr, hz), dev_idx, expected_feat=f_rr, timeout_ms=450)
                if resp is not None:
                    return ControlResult(True, key, hz, f"回报率已切换至 {hz} Hz")
                return ControlResult(False, key, value, "设备未确认回报率切换（可能处于休眠）")
    except Exception as exc:
        return ControlResult(False, key, value, f"HID++ 写入异常：{exc}")
    return ControlResult(False, key, value, "不支持的罗技参数")


def _read_mchose_params(group: PhysicalHidGroup) -> list[DeviceParam]:
    nodes = group.find_nodes(usage_page=0xFF90, min_out_len=64)
    if not nodes:
        return []
    eq_mode = 0
    try:
        with HidConnection(nodes[0]) as conn:
            conn.drain(8)
            resp = conn.write_read(
                build_mchose_get_eq(),
                timeout_ms=600,
                match_fn=lambda d: parse_mchose_eq_response(d) is not None,
            )
            parsed = parse_mchose_eq_response(resp) if resp else None
            if parsed is not None:
                eq_mode = parsed
    except Exception:
        pass
    return [
        DeviceParam(
            key="mchose_eq_mode",
            label="耳机硬件 EQ 音效模式",
            section="硬件参数 (MCHOSE M-HUB)",
            param_type=ParamType.CHOICE,
            value=eq_mode,
            choices=MCHOSE_EQ_CHOICES,
            hint="通过 0xFF90 HID 实时切换迈从耳机 DSP 音效",
        )
    ]


def _apply_mchose_param(group: PhysicalHidGroup, key: str, value) -> ControlResult:
    nodes = group.find_nodes(usage_page=0xFF90, min_out_len=64)
    if not nodes:
        return ControlResult(False, key, value, "未找到迈从 M-HUB 控制接口")
    mode = max(0, min(2, int(value)))
    mode_name = dict((v, k) for k, v in MCHOSE_EQ_CHOICES).get(mode, str(mode))
    try:
        with HidConnection(nodes[0]) as conn:
            conn.drain(8)
            if not conn.write(build_mchose_set_eq(mode)):
                return ControlResult(False, key, value, "发送 EQ 指令失败")
            time.sleep(0.06)
            verify = conn.write_read(
                build_mchose_get_eq(),
                timeout_ms=500,
                match_fn=lambda d: parse_mchose_eq_response(d) is not None,
            )
            confirmed = parse_mchose_eq_response(verify) if verify else mode
            return ControlResult(True, key, confirmed if confirmed is not None else mode, f"硬件 EQ 已切换为：{mode_name}")
    except Exception as exc:
        return ControlResult(False, key, value, f"迈从指令异常：{exc}")


def _read_razer_params(device: DeviceInfo) -> list[DeviceParam]:
    params: list[DeviceParam] = []
    if device.category == DeviceCategory.MOUSE:
        params.extend(
            [
                DeviceParam(
                    key="razer_dpi",
                    label="雷蛇鼠标 DPI",
                    section="硬件参数 (Razer HID)",
                    param_type=ParamType.SLIDER,
                    value=1600,
                    min_val=400,
                    max_val=20000,
                    step=100,
                    unit=" DPI",
                    presets=[("800", 800), ("1600", 1600), ("3200", 3200)],
                ),
                DeviceParam(
                    key="razer_polling_rate",
                    label="轮询回报率",
                    section="硬件参数 (Razer HID)",
                    param_type=ParamType.CHOICE,
                    value=1000,
                    choices=[("125 Hz", 125), ("500 Hz", 500), ("1000 Hz", 1000)],
                ),
            ]
        )
    params.append(
        DeviceParam(
            key="razer_brightness",
            label="灯光亮度",
            section="硬件参数 (Razer HID)",
            param_type=ParamType.SLIDER,
            value=80,
            min_val=0,
            max_val=100,
            step=5,
            unit="%",
            presets=[("关闭", 0), ("50%", 50), ("100%", 100)],
        )
    )
    params.append(
        DeviceParam(
            key="razer_idle_min",
            label="无线空闲休眠时间",
            section="硬件参数 (Razer HID)",
            param_type=ParamType.CHOICE,
            value=5,
            choices=[("1 分钟", 1), ("5 分钟", 5), ("10 分钟", 10), ("15 分钟", 15)],
        )
    )
    return params


def _apply_razer_param(group: PhysicalHidGroup, key: str, value) -> ControlResult:
    nodes = sorted([n for n in group.nodes if n.feat_len in (90, 91)], key=lambda n: -n.usage_page)
    if not nodes:
        return ControlResult(False, key, value, "未找到 Razer Feature Report 节点")
    node = nodes[0]
    builders = {
        "razer_dpi": lambda v: build_razer_set_dpi(0x1F, int(v)),
        "razer_polling_rate": lambda v: build_razer_set_polling_rate(0x1F, int(v)),
        "razer_brightness": lambda v: build_razer_set_brightness(0x1F, int(v)),
        "razer_idle_min": lambda v: build_razer_set_idle_time(0x1F, int(v)),
    }
    builder = builders.get(key)
    if not builder:
        return ControlResult(False, key, value, "未知 Razer 参数")
    pkt90 = builder(value)
    payload = (b"\x00" + pkt90) if node.feat_len == 91 else pkt90
    try:
        with HidConnection(node) as conn:
            if conn.set_feature(payload, length=node.feat_len):
                return ControlResult(True, key, value, "已写入 Razer 硬件参数")
            return ControlResult(False, key, value, "Razer 设备未响应写入")
    except Exception as exc:
        return ControlResult(False, key, value, f"Razer 写入失败：{exc}")


def _read_headset_vendor_params(device: DeviceInfo) -> list[DeviceParam]:
    vid = device.vid or 0
    if vid == 0x1038:  # SteelSeries
        return [
            DeviceParam(
                key="ss_sidetone",
                label="麦克风耳返监听 (Sidetone)",
                section="硬件参数 (SteelSeries)",
                param_type=ParamType.CHOICE,
                value=0,
                choices=[("关闭", 0), ("低", 33), ("中", 66), ("高", 100)],
            ),
            DeviceParam(
                key="ss_inactive_min",
                label="无操作自动关机",
                section="硬件参数 (SteelSeries)",
                param_type=ParamType.CHOICE,
                value=15,
                choices=[("从不", 0), ("10 分钟", 10), ("15 分钟", 15), ("30 分钟", 30)],
            ),
        ]
    if vid == 0x03F0 and "alpha" in device.name.lower():  # HyperX Cloud Alpha
        return [
            DeviceParam(
                key="hx_sidetone",
                label="麦克风耳返监听 (Sidetone)",
                section="硬件参数 (HyperX)",
                param_type=ParamType.TOGGLE,
                value=False,
            ),
            DeviceParam(
                key="hx_voice_prompt",
                label="耳机语音提示音",
                section="硬件参数 (HyperX)",
                param_type=ParamType.TOGGLE,
                value=True,
            ),
            DeviceParam(
                key="hx_inactive_min",
                label="无操作自动关机",
                section="硬件参数 (HyperX)",
                param_type=ParamType.CHOICE,
                value=15,
                choices=[("从不", 0), ("10 分钟", 10), ("20 分钟", 20), ("30 分钟", 30)],
            ),
        ]
    return []


def read_hid_hardware_params(device: DeviceInfo) -> list[DeviceParam]:
    """Read hardware-specific parameters for supported brands."""
    if device.connection == ConnectionType.BLUETOOTH and device.vid != LOGITECH_VID:
        return []
    group = _find_matching_hid_group(device)
    if group is None:
        return []

    if device.vid == LOGITECH_VID and "HID++" in (device.protocol or ""):
        return _read_logitech_params(device, group)
    if "MCHOSE M-HUB" in (device.protocol or "") or (device.vid, device.pid) in ((0x291D, 0x385D), (0x3837, 0x6045)):
        return _read_mchose_params(group)
    if device.vid == RAZER_VID and "Razer" in (device.protocol or ""):
        return _read_razer_params(device)
    return _read_headset_vendor_params(device)


def apply_hid_hardware_param(device: DeviceInfo, key: str, value) -> ControlResult:
    """Apply hardware-specific parameter update via HID."""
    group = _find_matching_hid_group(device)
    if group is None:
        return ControlResult(False, key, value, "设备已断开或未找到对应 HID 接口")

    if key.startswith("logi_"):
        return _apply_logitech_param(device, group, key, value)
    if key == "mchose_eq_mode":
        return _apply_mchose_param(group, key, value)
    if key.startswith("razer_"):
        return _apply_razer_param(group, key, value)
    if key.startswith("ss_"):
        nodes = group.find_nodes(usage_page=0xFFC0) or group.find_nodes(usage_page=0xFF43)
        if not nodes:
            return ControlResult(False, key, value, "未找到 SteelSeries 控制接口")
        is_nova = nodes[0].usage_page == 0xFFC0
        pkt = build_steelseries_sidetone(int(value), is_nova) if key == "ss_sidetone" else build_steelseries_inactive_time(int(value), is_nova)
        try:
            with HidConnection(nodes[0]) as conn:
                ok = conn.write(pkt)
                return ControlResult(ok, key, value, "已写入 SteelSeries 耳机设置" if ok else "写入失败")
        except Exception as exc:
            return ControlResult(False, key, value, str(exc))

    if key.startswith("hx_"):
        nodes = [n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len >= 20]
        if not nodes:
            return ControlResult(False, key, value, "未找到 HyperX 控制接口")
        if key == "hx_sidetone":
            pkt = build_hyperx_alpha_sidetone(bool(value))
        elif key == "hx_voice_prompt":
            pkt = build_hyperx_alpha_voice_prompt(bool(value))
        else:
            pkt = build_hyperx_alpha_inactive(int(value))
        try:
            with HidConnection(nodes[0]) as conn:
                ok = conn.write(pkt)
                return ControlResult(ok, key, value, "已写入 HyperX 耳机设置" if ok else "写入失败")
        except Exception as exc:
            return ControlResult(False, key, value, str(exc))

    return ControlResult(False, key, value, "不支持的硬件参数")
