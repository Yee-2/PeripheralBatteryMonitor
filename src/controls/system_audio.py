"""Windows CoreAudio (pycaw) playback & microphone control for headsets."""

from __future__ import annotations

import ctypes
from typing import Optional

from src.controls.models import ControlResult, DeviceParam, ParamType


class _ComScope:
    """Safe COM initialization scope compatible with already-initialized STA/MTA threads."""

    def __init__(self) -> None:
        self._need_uninit = False

    def __enter__(self) -> "_ComScope":
        import comtypes

        try:
            hr = ctypes.windll.ole32.CoInitializeEx(None, 0x0)  # COINIT_MULTITHREADED
            if hr in (0, 1):  # S_OK or S_FALSE
                self._need_uninit = True
        except Exception:
            try:
                comtypes.CoInitialize()
                self._need_uninit = True
            except Exception:
                pass
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._need_uninit:
            try:
                ctypes.windll.ole32.CoUninitialize()
            except Exception:
                pass


def _name_match_score(endpoint_name: str, target_name: str) -> int:
    ep = (endpoint_name or "").lower()
    tgt = (target_name or "").lower()
    if not ep or not tgt:
        return 0
    # Strip generic noise words
    tokens = [t for t in tgt.replace("-", " ").replace("(", " ").replace(")", " ").split() if len(t) >= 2]
    if not tokens:
        return 0
    hits = sum(1 for t in tokens if t in ep)
    if hits == len(tokens):
        return 100 + len(tgt)
    if hits > 0:
        return hits * 20
    return 0


def _find_audio_endpoint(target_name: str, data_flow: int):
    """Find matching AudioDevice via pycaw (data_flow: 0=Render/Output, 1=Capture/Mic)."""
    from pycaw.pycaw import AudioUtilities

    id_prefix = "{0.0.0." if data_flow == 0 else "{0.0.1."
    best_dev = None
    best_score = 0
    fallback_dev = None

    try:
        devices = AudioUtilities.GetAllDevices()
        for dev in devices:
            try:
                if getattr(dev, "state", None) is not None and int(dev.state.value) != 1:
                    continue
                dev_id = str(getattr(dev, "id", "") or "")
                if not dev_id.startswith(id_prefix):
                    continue
                if fallback_dev is None:
                    fallback_dev = dev
                fname = getattr(dev, "FriendlyName", "") or ""
                score = _name_match_score(fname, target_name)
                if score > best_score:
                    best_score = score
                    best_dev = dev
            except Exception:
                continue
    except Exception:
        best_dev = None

    if best_dev is not None and best_score >= 20:
        return best_dev, True

    # Fallback to default speaker / microphone
    try:
        if data_flow == 0:
            default_ep = AudioUtilities.GetSpeakers()
        else:
            default_ep = AudioUtilities.GetMicrophone()
        if default_ep is not None:
            return default_ep, False
    except Exception:
        pass
    return fallback_dev, False


def _read_endpoint_state(dev) -> Optional[tuple[int, bool, str]]:
    if dev is None:
        return None
    try:
        ep_vol = getattr(dev, "EndpointVolume", None)
        if ep_vol is None:
            return None
        vol = round(float(ep_vol.GetMasterVolumeLevelScalar()) * 100.0)
        muted = bool(ep_vol.GetMute())
        fname = getattr(dev, "FriendlyName", "") or "默认音频设备"
        return max(0, min(100, vol)), muted, fname
    except Exception:
        return None


def read_headset_audio_params(device_name: str) -> list[DeviceParam]:
    """Read playback & microphone volume/mute controls for a headset."""
    params: list[DeviceParam] = []
    with _ComScope():
        out_dev, out_exact = _find_audio_endpoint(device_name, 0)
        out_state = _read_endpoint_state(out_dev)
        if out_state is not None:
            vol, muted, ep_name = out_state
            tag = f"已匹配端点：{ep_name}" if out_exact else f"系统默认输出：{ep_name}"
            params.append(
                DeviceParam(
                    key="audio_output_volume",
                    label="耳机输出音量",
                    section="Windows 系统调节",
                    param_type=ParamType.SLIDER,
                    value=vol,
                    min_val=0,
                    max_val=100,
                    step=1,
                    unit="%",
                    presets=[("25%", 25), ("50%", 50), ("75%", 75), ("100%", 100)],
                    hint=tag,
                )
            )
            params.append(
                DeviceParam(
                    key="audio_output_mute",
                    label="耳机静音",
                    section="Windows 系统调节",
                    param_type=ParamType.TOGGLE,
                    value=muted,
                    hint=tag,
                )
            )

        mic_dev, mic_exact = _find_audio_endpoint(device_name, 1)
        mic_state = _read_endpoint_state(mic_dev)
        if mic_state is not None:
            mvol, mmuted, mname = mic_state
            mtag = f"已匹配麦克风：{mname}" if mic_exact else f"系统默认麦克风：{mname}"
            params.append(
                DeviceParam(
                    key="audio_mic_volume",
                    label="麦克风增益音量",
                    section="Windows 系统调节",
                    param_type=ParamType.SLIDER,
                    value=mvol,
                    min_val=0,
                    max_val=100,
                    step=1,
                    unit="%",
                    presets=[("50%", 50), ("80%", 80), ("100%", 100)],
                    hint=mtag,
                )
            )
            params.append(
                DeviceParam(
                    key="audio_mic_mute",
                    label="麦克风静音",
                    section="Windows 系统调节",
                    param_type=ParamType.TOGGLE,
                    value=mmuted,
                    hint=mtag,
                )
            )

    return params


def apply_headset_audio_param(device_name: str, key: str, value) -> ControlResult:
    """Apply playback or microphone volume/mute update via CoreAudio."""
    data_flow = 0 if key.startswith("audio_output_") else 1
    with _ComScope():
        dev, _ = _find_audio_endpoint(device_name, data_flow)
        if dev is None or getattr(dev, "EndpointVolume", None) is None:
            return ControlResult(False, key, value, "未找到可用的 Windows 音频端点")
        ep_vol = dev.EndpointVolume
        try:
            if key in ("audio_output_volume", "audio_mic_volume"):
                pct = max(0, min(100, int(value)))
                ep_vol.SetMasterVolumeLevelScalar(pct / 100.0, None)
                return ControlResult(True, key, pct, f"已设置为 {pct}%")
            if key in ("audio_output_mute", "audio_mic_mute"):
                muted = bool(value)
                ep_vol.SetMute(1 if muted else 0, None)
                return ControlResult(True, key, muted, "已静音" if muted else "已取消静音")
        except Exception as exc:
            return ControlResult(False, key, value, f"音频调节失败：{exc}")
    return ControlResult(False, key, value, "未知音频参数")
