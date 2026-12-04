"""Logitech HID++ 2.0 full hardware control adapter (mice, keyboards, headsets)."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from src.backends.base import PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.backends.protocols.logitech import (
    LOGITECH_VID,
    _hidpp_xfer,
    build_hidpp_long,
)
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.controls.vendors.base import VendorControlAdapter
from src.models import ConnectionType, DeviceCategory, DeviceInfo

FEAT_ADJUSTABLE_DPI = 0x2201
FEAT_SMARTSHIFT = 0x2110
FEAT_SMARTSHIFT_V2 = 0x2111
FEAT_HIRES_WHEEL = 0x2120
FEAT_HIRES_WHEEL_V2 = 0x2121
FEAT_ONBOARD_PROFILES = 0x8100
FEAT_REPORT_RATE = 0x8060
FEAT_EXTENDED_REPORT_RATE = 0x8061
FEAT_FN_INVERSION = 0x40A0
FEAT_FN_INVERSION_V2 = 0x40A2
FEAT_FN_INVERSION_V3 = 0x40A3
FEAT_BACKLIGHT_V1 = 0x1982
FEAT_BACKLIGHT_V2 = 0x1983
FEAT_RGB_EFFECTS = 0x8070
FEAT_RGB_EFFECTS_V2 = 0x8071
FEAT_SIDETONE = 0x8300

SECTION_LOGI = "硬件参数 (Logitech HID++)"


# --- Pure packet builders & parsers ---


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
    clamped = max(100, min(44000, int(dpi)))
    return build_hidpp_long(
        dev_idx,
        fidx,
        0x03,
        [0x00, (clamped >> 8) & 0xFF, clamped & 0xFF],
    )


def parse_logi_report_rate_mask(mask: int) -> list[int]:
    """Decode HID++ 0x8060 bitmask (bit i = interval (i+1) ms) into Hz list."""
    rates: list[int] = []
    for bit, hz in ((0, 1000), (1, 500), (3, 250), (7, 125)):
        if mask & (1 << bit):
            rates.append(hz)
    return rates or [125, 250, 500, 1000]


def build_logi_set_report_rate(dev_idx: int, fidx: int, hz: int) -> bytes:
    """Build HID++ 2.0 0x8060 fn=2 setReportRate command."""
    interval_ms = {1000: 1, 500: 2, 250: 4, 125: 8}.get(
        int(hz), max(1, min(8, round(1000 / max(125, int(hz)))))
    )
    return build_hidpp_long(dev_idx, fidx, 0x02, [interval_ms])


def parse_logi_extended_report_rates(mask: int) -> list[int]:
    """Decode HID++ 0x8061 extended report rate bitmask into sorted Hz list."""
    mapping = (
        (0, 125),
        (1, 250),
        (2, 500),
        (3, 1000),
        (4, 2000),
        (5, 4000),
        (6, 8000),
    )
    rates = [hz for bit, hz in mapping if mask & (1 << bit)]
    return sorted(rates) if rates else [125, 250, 500, 1000]


def parse_logi_extended_current_rate(resp: bytes) -> Optional[int]:
    """Parse HID++ 0x8061 getReportRate response -> Hz."""
    if len(resp) < 5:
        return None
    idx = int(resp[4])
    idx_to_hz = {0: 125, 1: 250, 2: 500, 3: 1000, 4: 2000, 5: 4000, 6: 8000}
    if idx in idx_to_hz:
        return idx_to_hz[idx]
    return None


def build_logi_set_extended_report_rate(dev_idx: int, fidx: int, hz: int) -> bytes:
    """Build HID++ 0x8061 fn=2 setReportRate command."""
    hz_to_idx = {125: 0, 250: 1, 500: 2, 1000: 3, 2000: 4, 4000: 5, 8000: 6}
    code = hz_to_idx.get(int(hz), 3)
    return build_hidpp_long(dev_idx, fidx, 0x02, [code])


def parse_logi_smartshift_status(resp: bytes) -> Optional[tuple[int, int]]:
    """Parse HID++ 0x2110/0x2111 getRatchetControlMode -> (wheel_mode 1=free/2=ratchet, auto_disengage 0..255)."""
    if len(resp) < 6:
        return None
    mode = int(resp[4])
    if mode not in (1, 2):
        mode = 2
    auto_dis = int(resp[5])
    return mode, auto_dis


def build_logi_set_smartshift(dev_idx: int, fidx: int, wheel_mode: int, auto_disengage: int = 0xFF) -> bytes:
    """Build HID++ 0x2110/0x2111 fn=1 setRatchetControlMode command."""
    m = 1 if int(wheel_mode) == 1 else 2
    auto = max(0, min(255, int(auto_disengage)))
    return build_hidpp_long(dev_idx, fidx, 0x01, [m, auto, auto])


def parse_logi_hires_wheel_mode(resp: bytes) -> Optional[tuple[bool, bool]]:
    """Parse HID++ 0x2120/0x2121 getWheelMode -> (hires_enabled, invert_enabled)."""
    if len(resp) < 5:
        return None
    flags = int(resp[4])
    hires = bool(flags & 0x02)
    invert = bool(flags & 0x04)
    return hires, invert


def build_logi_set_hires_wheel_mode(dev_idx: int, fidx: int, hires: bool, invert: bool) -> bytes:
    """Build HID++ 0x2120/0x2121 fn=2 setWheelMode command."""
    flags = (0x02 if hires else 0x00) | (0x04 if invert else 0x00)
    return build_hidpp_long(dev_idx, fidx, 0x02, [flags])


def parse_logi_onboard_desc(resp: bytes) -> Optional[int]:
    """Parse HID++ 0x8100 fn=0 getDescription -> number of onboard profile slots."""
    if len(resp) < 8:
        return None
    count = int(resp[7])
    return count if 0 < count <= 16 else None


def parse_logi_onboard_mode(resp: bytes) -> Optional[int]:
    """Parse HID++ 0x8100 fn=2 getOnboardMode -> 1 (Onboard) or 2 (Host)."""
    if len(resp) < 5:
        return None
    mode = int(resp[4])
    return mode if mode in (1, 2) else None


def build_logi_set_onboard_mode(dev_idx: int, fidx: int, mode: int) -> bytes:
    """Build HID++ 0x8100 fn=1 setOnboardMode command (1=Onboard, 2=Host)."""
    return build_hidpp_long(dev_idx, fidx, 0x01, [1 if int(mode) == 1 else 2])


def parse_logi_current_profile(resp: bytes) -> Optional[int]:
    """Parse HID++ 0x8100 fn=4 getCurrentProfile -> slot index 1..N."""
    if len(resp) < 6:
        return None
    slot = ((resp[4] << 8) | resp[5]) & 0xFF
    return slot if 1 <= slot <= 16 else None


def build_logi_set_current_profile(dev_idx: int, fidx: int, slot: int) -> bytes:
    """Build HID++ 0x8100 fn=3 setCurrentProfile command."""
    s = max(1, min(16, int(slot)))
    return build_hidpp_long(dev_idx, fidx, 0x03, [0x00, s])


def parse_logi_fn_inversion(resp: bytes) -> Optional[bool]:
    """Parse HID++ 0x40A0/0x40A2/0x40A3 getGlobalFnInversion -> bool."""
    if len(resp) < 5:
        return None
    return bool(resp[4] & 0x01)


def build_logi_set_fn_inversion(dev_idx: int, fidx: int, inverted: bool) -> bytes:
    """Build HID++ 0x40A0/0x40A2/0x40A3 fn=1 setGlobalFnInversion command."""
    return build_hidpp_long(dev_idx, fidx, 0x01, [0x00, 0x01 if inverted else 0x00])


def parse_logi_backlight_status(resp: bytes) -> Optional[tuple[bool, int]]:
    """Parse HID++ 0x1982/0x1983 getBacklightConfig -> (enabled, level)."""
    if len(resp) < 7:
        return None
    enabled = bool(resp[4] & 0x01)
    level = int(resp[6])
    return enabled, max(0, min(100, level))


def build_logi_set_backlight(dev_idx: int, fidx: int, enabled: bool, level: int) -> bytes:
    """Build HID++ 0x1982/0x1983 fn=1 setBacklightConfig command."""
    lvl = max(0, min(100, int(level)))
    return build_hidpp_long(dev_idx, fidx, 0x01, [0x01 if enabled else 0x00, 0x00, lvl])


def build_logi_set_sidetone(dev_idx: int, fidx: int, pct: int) -> bytes:
    """Build HID++ 0x8300 fn=1 setSidetoneLevel command (0..100)."""
    return build_hidpp_long(dev_idx, fidx, 0x01, [max(0, min(100, int(pct)))])


def build_logi_set_rgb_effect(dev_idx: int, fidx: int, effect_id: int) -> bytes:
    """Build HID++ 0x8070/0x8071 simple LED effect setter (0=Off, 1=Static, 2=Pulse, 3=Cycle)."""
    eff = max(0, min(3, int(effect_id)))
    return build_hidpp_long(dev_idx, fidx, 0x02, [0x00, eff, 0x00, 0x00, 0x00, 0x00])


# --- Live adapter implementation ---


def _pick_hidpp_node(group: PhysicalHidGroup):
    vendor_nodes = group.find_nodes(usage_page=0xFF00)
    return next((n for n in vendor_nodes if n.out_len == 20 or n.in_len == 20 or n.usage == 0x0002), None)


def _query_fidx(conn: HidConnection, dev_idx: int, feat_id: int, timeout_ms: int = 260) -> Optional[int]:
    req = build_hidpp_long(dev_idx, 0x00, 0x00, [(feat_id >> 8) & 0xFF, feat_id & 0xFF])
    resp = _hidpp_xfer(conn, req, dev_idx, expected_feat=0x00, timeout_ms=timeout_ms)
    if resp and len(resp) >= 5 and resp[4] != 0:
        return int(resp[4])
    return None


def _query_first_fidx(conn: HidConnection, dev_idx: int, feat_ids: tuple[int, ...]) -> tuple[Optional[int], Optional[int]]:
    for fid in feat_ids:
        idx = _query_fidx(conn, dev_idx, fid)
        if idx:
            return fid, idx
    return None, None


class LogitechControlAdapter(VendorControlAdapter):
    vendor_name = "logitech"

    def supports(self, device: DeviceInfo, group: Optional[PhysicalHidGroup] = None) -> bool:
        return device.vid == LOGITECH_VID and "HID++" in (device.protocol or "")

    def read_params(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        cached: Mapping[str, Any],
    ) -> list[DeviceParam]:
        node = _pick_hidpp_node(group)
        if node is None:
            return []
        dev_idx = int(device.extra.get("slot", 0xFF if device.connection == ConnectionType.BLUETOOTH else 1))
        params: list[DeviceParam] = []

        try:
            with HidConnection(node) as conn:
                conn.drain(8)
                # Fast ping to avoid stalling on sleeping wireless devices
                ping = build_hidpp_long(dev_idx, 0x00, 0x01, [0x00, 0x00, 0x5A])
                if not _hidpp_xfer(conn, ping, dev_idx, expected_feat=0x00, timeout_ms=300):
                    return []

                # 1. Adjustable DPI (0x2201)
                f_dpi = _query_fidx(conn, dev_idx, FEAT_ADJUSTABLE_DPI)
                if f_dpi:
                    r_list = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_dpi, 0x01, [0]), dev_idx, expected_feat=f_dpi, timeout_ms=280)
                    r_cur = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_dpi, 0x02, [0]), dev_idx, expected_feat=f_dpi, timeout_ms=280)
                    cur_dpi = parse_logi_current_dpi(r_cur) if r_cur else None
                    min_d, max_d, step_d = parse_logi_dpi_list(r_list) if r_list else (400, 16000, 50)
                    if cur_dpi is not None:
                        presets = [(str(p), p) for p in (400, 800, 1600, 2400, 3200) if min_d <= p <= max_d]
                        params.append(
                            DeviceParam(
                                key="logi_dpi",
                                label="鼠标硬件 DPI",
                                section=SECTION_LOGI,
                                param_type=ParamType.SLIDER,
                                value=cur_dpi,
                                min_val=min_d,
                                max_val=max_d,
                                step=step_d,
                                unit=" DPI",
                                presets=presets,
                                hint="写入罗技板载光学传感器灵敏度",
                            )
                        )

                # 2. Report rate (prefer 0x8061 extended, fallback 0x8060)
                f_ext_rr = _query_fidx(conn, dev_idx, FEAT_EXTENDED_REPORT_RATE)
                if f_ext_rr:
                    r_mask = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_ext_rr, 0x00), dev_idx, expected_feat=f_ext_rr, timeout_ms=260)
                    r_cur = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_ext_rr, 0x01), dev_idx, expected_feat=f_ext_rr, timeout_ms=260)
                    mask = r_mask[4] if (r_mask and len(r_mask) >= 5) else 0x0F
                    supported = parse_logi_extended_report_rates(mask)
                    cur_hz = parse_logi_extended_current_rate(r_cur) if r_cur else None
                    if cur_hz is None or cur_hz not in supported:
                        cur_hz = min(supported, key=lambda x: abs(x - (cur_hz or 1000)))
                    params.append(
                        DeviceParam(
                            key="logi_report_rate",
                            label="无线轮询回报率",
                            section=SECTION_LOGI,
                            param_type=ParamType.CHOICE,
                            value=cur_hz,
                            choices=[(f"{hz} Hz", hz) for hz in sorted(supported)],
                            hint="支持扩展高刷回报率；125~500 Hz 更省电",
                        )
                    )
                else:
                    f_rr = _query_fidx(conn, dev_idx, FEAT_REPORT_RATE)
                    if f_rr:
                        r_mask = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_rr, 0x00), dev_idx, expected_feat=f_rr, timeout_ms=260)
                        r_cur_rr = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_rr, 0x01), dev_idx, expected_feat=f_rr, timeout_ms=260)
                        mask = r_mask[4] if (r_mask and len(r_mask) >= 5) else 0x8B
                        supported = parse_logi_report_rate_mask(mask)
                        cur_interval = r_cur_rr[4] if (r_cur_rr and len(r_cur_rr) >= 5 and r_cur_rr[4] > 0) else 1
                        cur_hz = round(1000 / cur_interval)
                        if cur_hz not in supported:
                            cur_hz = min(supported, key=lambda x: abs(x - cur_hz))
                        params.append(
                            DeviceParam(
                                key="logi_report_rate",
                                label="无线轮询回报率",
                                section=SECTION_LOGI,
                                param_type=ParamType.CHOICE,
                                value=cur_hz,
                                choices=[(f"{hz} Hz", hz) for hz in sorted(supported)],
                                hint="高回报率更跟手，125~500 Hz 更省电",
                            )
                        )

                # 3. SmartShift (0x2110 / 0x2111)
                _, f_ss = _query_first_fidx(conn, dev_idx, (FEAT_SMARTSHIFT_V2, FEAT_SMARTSHIFT))
                if f_ss:
                    r_ss = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_ss, 0x00), dev_idx, expected_feat=f_ss, timeout_ms=260)
                    parsed_ss = parse_logi_smartshift_status(r_ss) if r_ss else None
                    if parsed_ss:
                        w_mode, auto_dis = parsed_ss
                        params.append(
                            DeviceParam(
                                key="logi_smartshift_mode",
                                label="SmartShift 滚轮模式",
                                section=SECTION_LOGI,
                                param_type=ParamType.CHOICE,
                                value=w_mode,
                                choices=[("刻度棘轮", 2), ("自由疾速", 1)],
                                hint="在精准段落感与极速飞轮间切换",
                            )
                        )
                        params.append(
                            DeviceParam(
                                key="logi_smartshift_threshold",
                                label="SmartShift 自动切换灵敏度",
                                section=SECTION_LOGI,
                                param_type=ParamType.SLIDER,
                                value=min(100, auto_dis),
                                min_val=0,
                                max_val=100,
                                step=5,
                                unit="%",
                                presets=[("关闭", 0), ("标准 (50%)", 50), ("灵敏 (80%)", 80)],
                                hint="数值越高越容易通过快速拨动触发自由滚动",
                            )
                        )

                # 4. Hi-Res Wheel (0x2120 / 0x2121)
                _, f_hr = _query_first_fidx(conn, dev_idx, (FEAT_HIRES_WHEEL_V2, FEAT_HIRES_WHEEL))
                if f_hr:
                    r_hr = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_hr, 0x01), dev_idx, expected_feat=f_hr, timeout_ms=260)
                    parsed_hr = parse_logi_hires_wheel_mode(r_hr) if r_hr else None
                    if parsed_hr:
                        hires_en, inv_en = parsed_hr
                        params.append(
                            DeviceParam(
                                key="logi_hires_scroll",
                                label="Hi-Res 高精度平滑滚动",
                                section=SECTION_LOGI,
                                param_type=ParamType.TOGGLE,
                                value=hires_en,
                                hint="启用高分辨率微步进滚动反馈",
                            )
                        )
                        params.append(
                            DeviceParam(
                                key="logi_wheel_invert",
                                label="反转滚轮滚动方向",
                                section=SECTION_LOGI,
                                param_type=ParamType.TOGGLE,
                                value=inv_en,
                                hint="切换为类触控板自然滚动方向",
                            )
                        )

                # 5. Onboard Memory Mode & Profile Slot (0x8100)
                f_ob = _query_fidx(conn, dev_idx, FEAT_ONBOARD_PROFILES)
                if f_ob:
                    r_desc = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_ob, 0x00), dev_idx, expected_feat=f_ob, timeout_ms=260)
                    r_mode = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_ob, 0x02), dev_idx, expected_feat=f_ob, timeout_ms=260)
                    ob_mode = parse_logi_onboard_mode(r_mode) if r_mode else None
                    if ob_mode is not None:
                        params.append(
                            DeviceParam(
                                key="logi_onboard_mode",
                                label="板载内存运行模式",
                                section=SECTION_LOGI,
                                param_type=ParamType.CHOICE,
                                value=ob_mode,
                                choices=[("板载内存模式", 1), ("软件托管模式", 2)],
                                hint="脱离驱动使用板载配置或由 G HUB 接管",
                            )
                        )
                    slot_cnt = parse_logi_onboard_desc(r_desc) if r_desc else None
                    r_slot = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_ob, 0x04), dev_idx, expected_feat=f_ob, timeout_ms=260)
                    cur_slot = parse_logi_current_profile(r_slot) if r_slot else None
                    if slot_cnt and slot_cnt >= 2 and cur_slot is not None:
                        params.append(
                            DeviceParam(
                                key="logi_profile_slot",
                                label="板载配置档位切换",
                                section=SECTION_LOGI,
                                param_type=ParamType.CHOICE,
                                value=min(slot_cnt, max(1, cur_slot)),
                                choices=[(f"档位 {i}", i) for i in range(1, min(slot_cnt, 5) + 1)],
                                hint="切换板载内存激活的配置档案（需处于板载模式）",
                            )
                        )

                # 6. Fn Inversion (0x40A0 / 0x40A2 / 0x40A3)
                _, f_fn = _query_first_fidx(
                    conn, dev_idx, (FEAT_FN_INVERSION_V3, FEAT_FN_INVERSION_V2, FEAT_FN_INVERSION)
                )
                if f_fn:
                    r_fn = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_fn, 0x00), dev_idx, expected_feat=f_fn, timeout_ms=260)
                    fn_inv = parse_logi_fn_inversion(r_fn) if r_fn else None
                    if fn_inv is not None:
                        params.append(
                            DeviceParam(
                                key="logi_fn_invert",
                                label="Fn 功能键默认反转 (F1-F12)",
                                section=SECTION_LOGI,
                                param_type=ParamType.TOGGLE,
                                value=fn_inv,
                                hint="开启后无需按 Fn 即可直接触发标准 F1-F12 功能",
                            )
                        )

                # 7. Keyboard / Mouse Backlight (0x1982 / 0x1983)
                _, f_bl = _query_first_fidx(conn, dev_idx, (FEAT_BACKLIGHT_V2, FEAT_BACKLIGHT_V1))
                if f_bl:
                    r_bl = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_bl, 0x00), dev_idx, expected_feat=f_bl, timeout_ms=260)
                    parsed_bl = parse_logi_backlight_status(r_bl) if r_bl else None
                    if parsed_bl:
                        bl_en, bl_lvl = parsed_bl
                        params.append(
                            DeviceParam(
                                key="logi_backlight_enable",
                                label="硬件背光开关",
                                section=SECTION_LOGI,
                                param_type=ParamType.TOGGLE,
                                value=bl_en,
                            )
                        )
                        params.append(
                            DeviceParam(
                                key="logi_backlight_level",
                                label="背光亮度级别",
                                section=SECTION_LOGI,
                                param_type=ParamType.SLIDER,
                                value=bl_lvl,
                                min_val=0,
                                max_val=100,
                                step=10,
                                unit="%",
                                presets=[("30%", 30), ("60%", 60), ("100%", 100)],
                            )
                        )

                # 8. RGB Effects (0x8070 / 0x8071)
                _, f_rgb = _query_first_fidx(conn, dev_idx, (FEAT_RGB_EFFECTS_V2, FEAT_RGB_EFFECTS))
                if f_rgb:
                    params.append(
                        DeviceParam(
                            key="logi_rgb_effect",
                            label="LIGHTSYNC 灯光模式",
                            section=SECTION_LOGI,
                            param_type=ParamType.CHOICE,
                            value=int(cached.get("logi_rgb_effect", 1)),
                            choices=[("关闭", 0), ("常亮", 1), ("呼吸", 2), ("光谱循环", 3)],
                            readable=False,
                        )
                    )

                # 9. Headset Sidetone (0x8300)
                if device.category == DeviceCategory.HEADSET:
                    f_st = _query_fidx(conn, dev_idx, FEAT_SIDETONE)
                    if f_st:
                        r_st = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_st, 0x00), dev_idx, expected_feat=f_st, timeout_ms=260)
                        cur_st = int(r_st[4]) if (r_st and len(r_st) >= 5 and r_st[4] <= 100) else int(cached.get("logi_sidetone", 0))
                        params.append(
                            DeviceParam(
                                key="logi_sidetone",
                                label="耳机麦克风耳返监听",
                                section=SECTION_LOGI,
                                param_type=ParamType.SLIDER,
                                value=cur_st,
                                min_val=0,
                                max_val=100,
                                step=10,
                                unit="%",
                                presets=[("关闭", 0), ("50%", 50), ("100%", 100)],
                            )
                        )
        except Exception:
            pass
        return params

    def apply_param(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        key: str,
        value: Any,
    ) -> ControlResult:
        node = _pick_hidpp_node(group)
        if node is None:
            return ControlResult(False, key, value, "未找到罗技 HID++ 通信节点")
        dev_idx = int(device.extra.get("slot", 0xFF if device.connection == ConnectionType.BLUETOOTH else 1))

        try:
            with HidConnection(node) as conn:
                conn.drain(8)
                if key == "logi_dpi":
                    f_dpi = _query_fidx(conn, dev_idx, FEAT_ADJUSTABLE_DPI)
                    if not f_dpi:
                        return ControlResult(False, key, value, "该设备不支持可调 DPI")
                    dpi = max(100, min(44000, int(value)))
                    resp = _hidpp_xfer(conn, build_logi_set_dpi(dev_idx, f_dpi, dpi), dev_idx, expected_feat=f_dpi, timeout_ms=420)
                    return ControlResult(resp is not None, key, dpi, f"硬件 DPI 已设置为 {dpi}" if resp else "设备未确认 DPI 写入（可能处于休眠）")

                if key == "logi_report_rate":
                    hz = int(value)
                    f_ext = _query_fidx(conn, dev_idx, FEAT_EXTENDED_REPORT_RATE)
                    if f_ext:
                        resp = _hidpp_xfer(conn, build_logi_set_extended_report_rate(dev_idx, f_ext, hz), dev_idx, expected_feat=f_ext, timeout_ms=420)
                        return ControlResult(resp is not None, key, hz, f"回报率已切换至 {hz} Hz" if resp else "回报率写入超时（设备可能休眠）")
                    f_rr = _query_fidx(conn, dev_idx, FEAT_REPORT_RATE)
                    if not f_rr:
                        return ControlResult(False, key, value, "该设备不支持回报率调节")
                    resp = _hidpp_xfer(conn, build_logi_set_report_rate(dev_idx, f_rr, hz), dev_idx, expected_feat=f_rr, timeout_ms=420)
                    return ControlResult(resp is not None, key, hz, f"回报率已切换至 {hz} Hz" if resp else "回报率写入超时（设备可能休眠）")

                if key in ("logi_smartshift_mode", "logi_smartshift_threshold"):
                    _, f_ss = _query_first_fidx(conn, dev_idx, (FEAT_SMARTSHIFT_V2, FEAT_SMARTSHIFT))
                    if not f_ss:
                        return ControlResult(False, key, value, "该设备不支持 SmartShift")
                    r_cur = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_ss, 0x00), dev_idx, expected_feat=f_ss, timeout_ms=260)
                    cur_mode, cur_auto = parse_logi_smartshift_status(r_cur) if r_cur else (2, 50)
                    new_mode = int(value) if key == "logi_smartshift_mode" else cur_mode
                    new_auto = int(value) if key == "logi_smartshift_threshold" else cur_auto
                    resp = _hidpp_xfer(conn, build_logi_set_smartshift(dev_idx, f_ss, new_mode, new_auto), dev_idx, expected_feat=f_ss, timeout_ms=400)
                    return ControlResult(resp is not None, key, value, "SmartShift 设置已更新" if resp else "SmartShift 写入失败")

                if key in ("logi_hires_scroll", "logi_wheel_invert"):
                    _, f_hr = _query_first_fidx(conn, dev_idx, (FEAT_HIRES_WHEEL_V2, FEAT_HIRES_WHEEL))
                    if not f_hr:
                        return ControlResult(False, key, value, "该设备不支持 Hi-Res 滚轮")
                    r_cur = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_hr, 0x01), dev_idx, expected_feat=f_hr, timeout_ms=260)
                    cur_hi, cur_inv = parse_logi_hires_wheel_mode(r_cur) if r_cur else (True, False)
                    new_hi = bool(value) if key == "logi_hires_scroll" else cur_hi
                    new_inv = bool(value) if key == "logi_wheel_invert" else cur_inv
                    resp = _hidpp_xfer(conn, build_logi_set_hires_wheel_mode(dev_idx, f_hr, new_hi, new_inv), dev_idx, expected_feat=f_hr, timeout_ms=400)
                    return ControlResult(resp is not None, key, bool(value), "滚轮特性设置已更新" if resp else "滚轮设置写入失败")

                if key == "logi_onboard_mode":
                    f_ob = _query_fidx(conn, dev_idx, FEAT_ONBOARD_PROFILES)
                    if not f_ob:
                        return ControlResult(False, key, value, "该设备不支持板载内存")
                    resp = _hidpp_xfer(conn, build_logi_set_onboard_mode(dev_idx, f_ob, int(value)), dev_idx, expected_feat=f_ob, timeout_ms=400)
                    return ControlResult(resp is not None, key, int(value), "板载内存模式已切换" if resp else "板载模式写入失败")

                if key == "logi_profile_slot":
                    f_ob = _query_fidx(conn, dev_idx, FEAT_ONBOARD_PROFILES)
                    if not f_ob:
                        return ControlResult(False, key, value, "该设备不支持板载配置档")
                    resp = _hidpp_xfer(conn, build_logi_set_current_profile(dev_idx, f_ob, int(value)), dev_idx, expected_feat=f_ob, timeout_ms=400)
                    return ControlResult(resp is not None, key, int(value), f"已切换到板载档位 {int(value)}" if resp else "档位切换失败（需先开启板载内存模式）")

                if key == "logi_fn_invert":
                    _, f_fn = _query_first_fidx(conn, dev_idx, (FEAT_FN_INVERSION_V3, FEAT_FN_INVERSION_V2, FEAT_FN_INVERSION))
                    if not f_fn:
                        return ControlResult(False, key, value, "该设备不支持 Fn 键反转")
                    resp = _hidpp_xfer(conn, build_logi_set_fn_inversion(dev_idx, f_fn, bool(value)), dev_idx, expected_feat=f_fn, timeout_ms=400)
                    return ControlResult(resp is not None, key, bool(value), "Fn 功能键设置已保存" if resp else "Fn 设置写入失败")

                if key in ("logi_backlight_enable", "logi_backlight_level"):
                    _, f_bl = _query_first_fidx(conn, dev_idx, (FEAT_BACKLIGHT_V2, FEAT_BACKLIGHT_V1))
                    if not f_bl:
                        return ControlResult(False, key, value, "该设备不支持背光调节")
                    r_bl = _hidpp_xfer(conn, build_hidpp_long(dev_idx, f_bl, 0x00), dev_idx, expected_feat=f_bl, timeout_ms=260)
                    cur_en, cur_lvl = parse_logi_backlight_status(r_bl) if r_bl else (True, 60)
                    new_en = bool(value) if key == "logi_backlight_enable" else cur_en
                    new_lvl = int(value) if key == "logi_backlight_level" else cur_lvl
                    resp = _hidpp_xfer(conn, build_logi_set_backlight(dev_idx, f_bl, new_en, new_lvl), dev_idx, expected_feat=f_bl, timeout_ms=400)
                    return ControlResult(resp is not None, key, value, "背光设置已更新" if resp else "背光设置写入失败")

                if key == "logi_rgb_effect":
                    _, f_rgb = _query_first_fidx(conn, dev_idx, (FEAT_RGB_EFFECTS_V2, FEAT_RGB_EFFECTS))
                    if not f_rgb:
                        return ControlResult(False, key, value, "该设备不支持 LIGHTSYNC 灯效")
                    resp = _hidpp_xfer(conn, build_logi_set_rgb_effect(dev_idx, f_rgb, int(value)), dev_idx, expected_feat=f_rgb, timeout_ms=400)
                    return ControlResult(resp is not None, key, int(value), "灯光模式已更新" if resp else "灯光模式写入失败")

                if key == "logi_sidetone":
                    f_st = _query_fidx(conn, dev_idx, FEAT_SIDETONE)
                    if not f_st:
                        return ControlResult(False, key, value, "该耳机不支持 HID++ 耳返监听")
                    resp = _hidpp_xfer(conn, build_logi_set_sidetone(dev_idx, f_st, int(value)), dev_idx, expected_feat=f_st, timeout_ms=400)
                    return ControlResult(resp is not None, key, int(value), f"耳返监听已设为 {int(value)}%" if resp else "耳返监听写入失败")
        except Exception as exc:
            return ControlResult(False, key, value, f"HID++ 写入异常：{exc}")

        return ControlResult(False, key, value, f"不支持的罗技参数：{key}")
