"""CompX CX52850 / Nordic 2.4G mouse hardware control adapter (MCHOSE / VGN / VXE / ATK / Rapoo / Dareu / Lamzu / Pulsar)."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from src.backends.base import PhysicalHidGroup
from src.backends.hid_transport import HidConnection
from src.backends.protocols.compx import COMPX_VIDS, compute_compx_checksum
from src.controls.models import ControlResult, DeviceParam, ParamType
from src.controls.vendors.base import VendorControlAdapter
from src.models import DeviceCategory, DeviceInfo

SECTION_COMPX = "硬件参数 (CompX 2.4G)"

# CompX config parameter register addresses (0x08 write / 0x09 read)
REG_POLLING_RATE = 0x00
REG_DPI_VALUE = 0x04
REG_LOD = 0x0A
REG_SLEEP_TIME = 0x0B
REG_DEBOUNCE = 0x0C
REG_MOTION_SYNC = 0x0D
REG_ANGLE_SNAP = 0x0F


def _finalize_compx(pkt: bytearray) -> bytes:
    pkt[16] = compute_compx_checksum(pkt)
    return bytes(pkt)


# --- Pure packet builders & parsers ---


def build_compx_read_reg(reg_addr: int, length: int = 1, report_len: int = 17) -> bytes:
    pkt = bytearray(max(17, report_len))
    pkt[0] = 0x08
    pkt[1] = 0x08
    pkt[4] = reg_addr & 0xFF
    pkt[5] = max(1, min(10, int(length)))
    return _finalize_compx(pkt)


def build_compx_write_reg(reg_addr: int, data: bytes | list[int], report_len: int = 17) -> bytes:
    pkt = bytearray(max(17, report_len))
    pkt[0] = 0x08
    pkt[1] = 0x07
    raw = bytes(data)[:10]
    pkt[4] = reg_addr & 0xFF
    pkt[5] = len(raw)
    pkt[6 : 6 + len(raw)] = raw
    return _finalize_compx(pkt)


def build_compx_set_dpi(dpi: int, report_len: int = 17) -> bytes:
    """Encode DPI (50-step unit + flags) into CompX DPI register."""
    clamped = max(100, min(26000, int(dpi)))
    step_val = clamped // 50
    hi, lo = (step_val >> 8) & 0xFF, step_val & 0xFF
    return build_compx_write_reg(REG_DPI_VALUE, [hi, lo], report_len=report_len)


def parse_compx_dpi_response(resp: bytes) -> Optional[int]:
    if len(resp) < 8 or resp[0] != 0x08 or resp[1] != 0x08 or resp[4] != REG_DPI_VALUE:
        return None
    step_val = (resp[6] << 8) | resp[7]
    dpi = step_val * 50
    return dpi if 100 <= dpi <= 26000 else None


def build_compx_set_polling_rate(hz: int, report_len: int = 17) -> bytes:
    hz_to_code = {1000: 0x01, 500: 0x02, 250: 0x04, 125: 0x08, 2000: 0x10, 4000: 0x20}
    code = hz_to_code.get(int(hz), 0x01)
    return build_compx_write_reg(REG_POLLING_RATE, [code], report_len=report_len)


def parse_compx_polling_response(resp: bytes) -> Optional[int]:
    if len(resp) < 7 or resp[0] != 0x08 or resp[1] != 0x08 or resp[4] != REG_POLLING_RATE:
        return None
    code_to_hz = {0x01: 1000, 0x02: 500, 0x04: 250, 0x08: 125, 0x10: 2000, 0x20: 4000}
    return code_to_hz.get(resp[6])


def build_compx_set_sleep_time(minutes: int, report_len: int = 17) -> bytes:
    # Stored as units of 10s (1 min = 6)
    units = max(3, min(180, int(minutes) * 6))
    return build_compx_write_reg(REG_SLEEP_TIME, [units], report_len=report_len)


def build_compx_set_debounce(ms: int, report_len: int = 17) -> bytes:
    return build_compx_write_reg(REG_DEBOUNCE, [max(0, min(20, int(ms)))], report_len=report_len)


def build_compx_set_lod(lod_mm: int, report_len: int = 17) -> bytes:
    code = 0x02 if int(lod_mm) >= 2 else 0x01
    return build_compx_write_reg(REG_LOD, [code], report_len=report_len)


def build_compx_set_motion_sync(enabled: bool, report_len: int = 17) -> bytes:
    return build_compx_write_reg(REG_MOTION_SYNC, [0x01 if enabled else 0x00], report_len=report_len)


def build_compx_set_angle_snap(enabled: bool, report_len: int = 17) -> bytes:
    return build_compx_write_reg(REG_ANGLE_SNAP, [0x01 if enabled else 0x00], report_len=report_len)


def _pick_compx_node(group: PhysicalHidGroup):
    candidates = sorted(
        [n for n in group.nodes if n.usage_page >= 0xFF00 and n.out_len in (17, 65) and n.in_len >= 17],
        key=lambda n: (0 if n.usage_page == 0xFF02 else 1, 0 if n.out_len == 17 else 1),
    )
    return candidates[0] if candidates else None


class CompxControlAdapter(VendorControlAdapter):
    vendor_name = "compx"

    def supports(self, device: DeviceInfo, group: Optional[PhysicalHidGroup] = None) -> bool:
        if "CompX" in (device.protocol or ""):
            return True
        return (device.vid or 0) in COMPX_VIDS and device.category == DeviceCategory.MOUSE

    def read_params(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        cached: Mapping[str, Any],
    ) -> list[DeviceParam]:
        if device.category != DeviceCategory.MOUSE:
            return []
        node = _pick_compx_node(group)
        if node is None:
            return []

        dpi_val: Optional[int] = None
        hz_val: Optional[int] = None
        try:
            with HidConnection(node) as conn:
                conn.drain(6)
                r_hz = conn.write_read(
                    build_compx_read_reg(REG_POLLING_RATE, 1, node.out_len),
                    timeout_ms=240,
                    match_fn=lambda d: parse_compx_polling_response(d) is not None,
                )
                hz_val = parse_compx_polling_response(r_hz) if r_hz else None

                r_dpi = conn.write_read(
                    build_compx_read_reg(REG_DPI_VALUE, 2, node.out_len),
                    timeout_ms=240,
                    match_fn=lambda d: parse_compx_dpi_response(d) is not None,
                )
                dpi_val = parse_compx_dpi_response(r_dpi) if r_dpi else None
        except Exception:
            pass

        hz_choices = [("125 Hz", 125), ("250 Hz", 250), ("500 Hz", 500), ("1000 Hz", 1000)]
        name_low = device.name.lower()
        if any(tok in name_low for tok in ("4k", "8k", "2k", "pro max", "ultra")):
            hz_choices.extend([("2000 Hz", 2000), ("4000 Hz", 4000)])

        return [
            DeviceParam(
                key="compx_dpi",
                label="鼠标硬件 DPI",
                section=SECTION_COMPX,
                param_type=ParamType.SLIDER,
                value=dpi_val if dpi_val is not None else int(cached.get("compx_dpi", 1600)),
                min_val=400,
                max_val=26000,
                step=50,
                unit=" DPI",
                presets=[("400", 400), ("800", 800), ("1600", 1600), ("3200", 3200), ("6400", 6400)],
                readable=dpi_val is not None,
            ),
            DeviceParam(
                key="compx_polling_rate",
                label="无线轮询回报率",
                section=SECTION_COMPX,
                param_type=ParamType.CHOICE,
                value=hz_val if hz_val is not None else int(cached.get("compx_polling_rate", 1000)),
                choices=hz_choices,
                readable=hz_val is not None,
            ),
            DeviceParam(
                key="compx_sleep_min",
                label="无线休眠时间",
                section=SECTION_COMPX,
                param_type=ParamType.CHOICE,
                value=int(cached.get("compx_sleep_min", 5)),
                choices=[("1 分钟", 1), ("3 分钟", 3), ("5 分钟", 5), ("10 分钟", 10), ("15 分钟", 15)],
                readable=False,
            ),
            DeviceParam(
                key="compx_debounce_ms",
                label="按键防抖延迟 (Debounce)",
                section=SECTION_COMPX,
                param_type=ParamType.SLIDER,
                value=int(cached.get("compx_debounce_ms", 4)),
                min_val=0,
                max_val=20,
                step=1,
                unit=" ms",
                presets=[("0 ms", 0), ("2 ms", 2), ("4 ms", 4), ("8 ms", 8)],
                readable=False,
            ),
            DeviceParam(
                key="compx_lod_mm",
                label="LOD 静默响应高度",
                section=SECTION_COMPX,
                param_type=ParamType.CHOICE,
                value=int(cached.get("compx_lod_mm", 1)),
                choices=[("1 mm (低)", 1), ("2 mm (高)", 2)],
                readable=False,
            ),
            DeviceParam(
                key="compx_motion_sync",
                label="Motion Sync (移动同步)",
                section=SECTION_COMPX,
                param_type=ParamType.TOGGLE,
                value=bool(cached.get("compx_motion_sync", True)),
                hint="对齐传感器与 USB 轮询帧以减少微抖动",
                readable=False,
            ),
            DeviceParam(
                key="compx_angle_snap",
                label="直线修正 (Angle Snapping)",
                section=SECTION_COMPX,
                param_type=ParamType.TOGGLE,
                value=bool(cached.get("compx_angle_snap", False)),
                hint="FPS 游戏建议关闭以保留原始轨迹",
                readable=False,
            ),
        ]

    def apply_param(
        self,
        device: DeviceInfo,
        group: PhysicalHidGroup,
        key: str,
        value: Any,
    ) -> ControlResult:
        node = _pick_compx_node(group)
        if node is None:
            return ControlResult(False, key, value, "未找到 CompX 控制接口")

        builders = {
            "compx_dpi": lambda v: build_compx_set_dpi(int(v), node.out_len),
            "compx_polling_rate": lambda v: build_compx_set_polling_rate(int(v), node.out_len),
            "compx_sleep_min": lambda v: build_compx_set_sleep_time(int(v), node.out_len),
            "compx_debounce_ms": lambda v: build_compx_set_debounce(int(v), node.out_len),
            "compx_lod_mm": lambda v: build_compx_set_lod(int(v), node.out_len),
            "compx_motion_sync": lambda v: build_compx_set_motion_sync(bool(v), node.out_len),
            "compx_angle_snap": lambda v: build_compx_set_angle_snap(bool(v), node.out_len),
        }
        builder = builders.get(key)
        if not builder:
            return ControlResult(False, key, value, f"未知 CompX 参数：{key}")
        pkt = builder(value)
        try:
            with HidConnection(node) as conn:
                conn.drain(4)
                ok = conn.write(pkt)
                return ControlResult(ok, key, value, "已写入 CompX 硬件参数" if ok else "CompX 写入失败")
        except Exception as exc:
            return ControlResult(False, key, value, f"CompX 写入异常：{exc}")
