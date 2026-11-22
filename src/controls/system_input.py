"""Windows system-level mouse & keyboard tuning via Win32 SystemParametersInfoW."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt

from src.controls.models import ControlResult, DeviceParam, ParamType

SPI_GETMOUSE = 0x0003
SPI_SETMOUSE = 0x0004
SPI_GETKEYBOARDSPEED = 0x000A
SPI_SETKEYBOARDSPEED = 0x000B
SPI_GETKEYBOARDDELAY = 0x0016
SPI_SETKEYBOARDDELAY = 0x0017
SPI_GETWHEELSCROLLLINES = 0x0068
SPI_SETWHEELSCROLLLINES = 0x0069
SPI_GETMOUSESPEED = 0x0070
SPI_SETMOUSESPEED = 0x0071

SPIF_UPDATEINIFILE = 0x0001
SPIF_SENDCHANGE = 0x0002
SPIF_FLAGS = SPIF_UPDATEINIFILE | SPIF_SENDCHANGE

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.SystemParametersInfoW.argtypes = [wt.UINT, wt.UINT, ctypes.c_void_p, wt.UINT]
_user32.SystemParametersInfoW.restype = wt.BOOL


def _spi_get_int(action: int) -> int:
    val = wt.INT(0)
    _user32.SystemParametersInfoW(action, 0, ctypes.byref(val), 0)
    return int(val.value)


def _spi_get_uint(action: int) -> int:
    val = wt.UINT(0)
    _user32.SystemParametersInfoW(action, 0, ctypes.byref(val), 0)
    return int(val.value)


def _spi_get_mouse_array() -> list[int]:
    arr = (wt.INT * 3)()
    _user32.SystemParametersInfoW(SPI_GETMOUSE, 0, ctypes.byref(arr), 0)
    return [int(arr[0]), int(arr[1]), int(arr[2])]


def read_mouse_system_params() -> list[DeviceParam]:
    speed = max(1, min(20, _spi_get_int(SPI_GETMOUSESPEED) or 10))
    mouse_arr = _spi_get_mouse_array()
    accel = bool(mouse_arr[2] != 0)
    wheel = max(1, min(10, _spi_get_uint(SPI_GETWHEELSCROLLLINES) or 3))

    return [
        DeviceParam(
            key="win_mouse_speed",
            label="系统指针移动速度",
            section="系统手感参数 (Windows)",
            param_type=ParamType.SLIDER,
            value=speed,
            min_val=1,
            max_val=20,
            step=1,
            presets=[("慢 (6)", 6), ("默认 (10)", 10), ("快 (14)", 14), ("极快 (18)", 18)],
            hint="对应 Windows 鼠标设置 1~20 档灵敏度",
        ),
        DeviceParam(
            key="win_mouse_accel",
            label="提高指针精确度 (鼠标加速)",
            section="系统手感参数 (Windows)",
            param_type=ParamType.TOGGLE,
            value=accel,
            hint="FPS 竞技玩家建议关闭以保持线性定位",
        ),
        DeviceParam(
            key="win_wheel_lines",
            label="滚轮单次滚动行数",
            section="系统手感参数 (Windows)",
            param_type=ParamType.SLIDER,
            value=wheel,
            min_val=1,
            max_val=10,
            step=1,
            unit=" 行",
            presets=[("3 行", 3), ("5 行", 5), ("8 行", 8)],
        ),
    ]


def apply_mouse_system_param(key: str, value) -> ControlResult:
    if key == "win_mouse_speed":
        v = max(1, min(20, int(value)))
        ok = bool(_user32.SystemParametersInfoW(SPI_SETMOUSESPEED, 0, ctypes.c_void_p(v), SPIF_FLAGS))
        return ControlResult(ok, key, v, f"指针速度已设为 {v}" if ok else "系统指针速度写入失败")

    if key == "win_mouse_accel":
        enabled = bool(value)
        arr = (wt.INT * 3)()
        if enabled:
            arr[0], arr[1], arr[2] = 6, 10, 1
        else:
            arr[0], arr[1], arr[2] = 0, 0, 0
        ok = bool(_user32.SystemParametersInfoW(SPI_SETMOUSE, 0, ctypes.byref(arr), SPIF_FLAGS))
        return ControlResult(ok, key, enabled, ("已开启鼠标加速" if enabled else "已关闭鼠标加速") if ok else "设置失败")

    if key == "win_wheel_lines":
        v = max(1, min(10, int(value)))
        ok = bool(_user32.SystemParametersInfoW(SPI_SETWHEELSCROLLLINES, v, None, SPIF_FLAGS))
        return ControlResult(ok, key, v, f"滚轮滚动已设为 {v} 行" if ok else "滚轮参数设置失败")

    return ControlResult(False, key, value, "未知鼠标系统参数")


def read_keyboard_system_params() -> list[DeviceParam]:
    delay = max(0, min(3, _spi_get_int(SPI_GETKEYBOARDDELAY)))
    speed = max(0, min(31, _spi_get_uint(SPI_GETKEYBOARDSPEED)))

    return [
        DeviceParam(
            key="win_kbd_delay",
            label="长按重复延迟",
            section="系统手感参数 (Windows)",
            param_type=ParamType.CHOICE,
            value=delay,
            choices=[("最短 (250ms)", 0), ("较短 (500ms)", 1), ("较长 (750ms)", 2), ("最长 (1s)", 3)],
            hint="按住按键不放后开始连续触发字符的等待时间",
        ),
        DeviceParam(
            key="win_kbd_speed",
            label="按键连发重复速率",
            section="系统手感参数 (Windows)",
            param_type=ParamType.SLIDER,
            value=speed,
            min_val=0,
            max_val=31,
            step=1,
            presets=[("15", 15), ("24", 24), ("最快 (31)", 31)],
            hint="数值越大连发速度越快（最高 31 ≈ 30 次/秒）",
        ),
    ]


def apply_keyboard_system_param(key: str, value) -> ControlResult:
    if key == "win_kbd_delay":
        v = max(0, min(3, int(value)))
        ok = bool(_user32.SystemParametersInfoW(SPI_SETKEYBOARDDELAY, v, None, SPIF_FLAGS))
        return ControlResult(ok, key, v, "键盘重复延迟已更新" if ok else "键盘延迟写入失败")

    if key == "win_kbd_speed":
        v = max(0, min(31, int(value)))
        ok = bool(_user32.SystemParametersInfoW(SPI_SETKEYBOARDSPEED, v, None, SPIF_FLAGS))
        return ControlResult(ok, key, v, f"键盘连发速率已设为 {v}" if ok else "键盘速率写入失败")

    return ControlResult(False, key, value, "未知键盘系统参数")
