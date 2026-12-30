"""Configuration persistence and Windows startup registry management."""

from __future__ import annotations

import json
import os
import sys
import winreg
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_DIR_NAME = "PeripheralBatteryMonitor"
RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "PeripheralBatteryMonitor"


def get_app_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    path = Path(base) / APP_DIR_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_config_path() -> Path:
    return get_app_data_dir() / "config.json"


def get_log_path() -> Path:
    return get_app_data_dir() / "app.log"


def _clean_str_list(val: object) -> list[str]:
    if not isinstance(val, list):
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in val:
        if isinstance(item, str) and item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _clean_hhmm(val: object, fallback: str) -> str:
    if not isinstance(val, str):
        return fallback
    parts = val.strip().split(":")
    if len(parts) != 2:
        return fallback
    try:
        h, m = int(parts[0]), int(parts[1])
        if 0 <= h <= 23 and 0 <= m <= 59:
            return f"{h:02d}:{m:02d}"
    except ValueError:
        pass
    return fallback


@dataclass
class AppConfig:
    poll_interval_sec: int = 15
    low_battery_threshold: int = 20
    enable_low_battery_notify: bool = True
    notify_full_charge: bool = False
    notify_disconnect: bool = False
    notify_reconnect: bool = False
    quiet_hours_enabled: bool = False
    quiet_hours_start: str = "23:00"
    quiet_hours_end: str = "08:00"
    close_to_tray: bool = True
    start_minimized: bool = False
    auto_start: bool = False
    show_wired_without_battery: bool = True
    low_power_mode: bool = False
    sanitize_diagnostics_export: bool = True
    theme: str = "light"  # "light" | "dark" (v3.2.0 defaults to crisp Indigo-Light matching design spec)
    tray_mode: str = "lowest"  # "lowest" | "pinned"
    tray_display_mode: str = "smart"  # "smart" | "numeric" | "device" | "brand"
    pinned_device_id: str = ""
    custom_names: dict[str, str] = field(default_factory=dict)
    custom_icons: dict[str, str] = field(default_factory=dict)
    device_low_thresholds: dict[str, int] = field(default_factory=dict)
    hidden_device_ids: list[str] = field(default_factory=list)
    favorite_device_ids: list[str] = field(default_factory=list)
    device_order: list[str] = field(default_factory=list)
    floating_pet_enabled: bool = True
    floating_pet_mode: str = "edge_dock"  # "edge_dock" | "fixed"
    floating_pet_dock_edge: str = "right"  # "left" | "right" | "top" | "bottom"
    floating_pet_x: int = -1
    floating_pet_y: int = -1
    floating_pet_lock_pos: bool = False
    floating_pet_auto_peek: bool = False
    floating_pet_keep_expanded: bool = False
    floating_pet_opacity: float = 0.95
    floating_pet_scale: float = 1.0
    pet_rail_layout: str = "auto"  # "auto" | "horizontal" | "vertical"
    pet_device_ids: list[str] = field(default_factory=list)
    saved_param_cache: dict[str, dict[str, object]] = field(default_factory=dict)

    def sanitize(self) -> "AppConfig":
        self.poll_interval_sec = max(5, min(300, int(self.poll_interval_sec)))
        self.low_battery_threshold = max(5, min(50, int(self.low_battery_threshold)))
        self.enable_low_battery_notify = bool(self.enable_low_battery_notify)
        self.notify_full_charge = bool(self.notify_full_charge)
        self.notify_disconnect = bool(self.notify_disconnect)
        self.notify_reconnect = bool(self.notify_reconnect)
        self.quiet_hours_enabled = bool(self.quiet_hours_enabled)
        self.quiet_hours_start = _clean_hhmm(self.quiet_hours_start, "23:00")
        self.quiet_hours_end = _clean_hhmm(self.quiet_hours_end, "08:00")
        self.low_power_mode = bool(self.low_power_mode)
        self.sanitize_diagnostics_export = bool(self.sanitize_diagnostics_export)
        if self.theme not in ("dark", "light"):
            self.theme = "light"
        if self.tray_mode not in ("lowest", "pinned"):
            self.tray_mode = "lowest"
        if self.tray_display_mode not in ("smart", "numeric", "device", "brand"):
            self.tray_display_mode = "smart"
        if not isinstance(self.custom_names, dict):
            self.custom_names = {}
        if not isinstance(self.custom_icons, dict):
            self.custom_icons = {}
        if not isinstance(self.device_low_thresholds, dict):
            self.device_low_thresholds = {}
        self.hidden_device_ids = _clean_str_list(self.hidden_device_ids)
        self.favorite_device_ids = _clean_str_list(self.favorite_device_ids)
        self.device_order = _clean_str_list(self.device_order)
        self.pet_device_ids = _clean_str_list(self.pet_device_ids)
        self.floating_pet_enabled = bool(self.floating_pet_enabled)
        if self.floating_pet_mode not in ("edge_dock", "fixed"):
            self.floating_pet_mode = "edge_dock"
        if self.floating_pet_dock_edge not in ("left", "right", "top", "bottom"):
            self.floating_pet_dock_edge = "right"
        if self.pet_rail_layout not in ("auto", "horizontal", "vertical"):
            self.pet_rail_layout = "auto"
        self.floating_pet_x = int(self.floating_pet_x)
        self.floating_pet_y = int(self.floating_pet_y)
        self.floating_pet_lock_pos = bool(self.floating_pet_lock_pos)
        self.floating_pet_auto_peek = bool(self.floating_pet_auto_peek)
        self.floating_pet_keep_expanded = bool(self.floating_pet_keep_expanded)
        try:
            op = float(self.floating_pet_opacity)
        except (TypeError, ValueError):
            op = 0.95
        self.floating_pet_opacity = max(0.4, min(1.0, op))
        try:
            sc = float(self.floating_pet_scale)
        except (TypeError, ValueError):
            sc = 1.0
        self.floating_pet_scale = max(0.8, min(1.4, sc))
        if not isinstance(self.saved_param_cache, dict):
            self.saved_param_cache = {}
        else:
            cleaned_cache: dict[str, dict[str, object]] = {}
            for dev_id, params_map in self.saved_param_cache.items():
                if isinstance(dev_id, str) and isinstance(params_map, dict):
                    cleaned_cache[dev_id] = dict(params_map)
            self.saved_param_cache = cleaned_cache
        return self


def clone_config(cfg: AppConfig) -> AppConfig:
    """Create a deep-copied AppConfig instance safe for dialog editing."""
    copied = AppConfig(**vars(cfg))
    copied.custom_names = dict(cfg.custom_names)
    copied.custom_icons = dict(cfg.custom_icons)
    copied.device_low_thresholds = dict(cfg.device_low_thresholds)
    copied.hidden_device_ids = list(cfg.hidden_device_ids)
    copied.favorite_device_ids = list(cfg.favorite_device_ids)
    copied.device_order = list(cfg.device_order)
    copied.pet_device_ids = list(cfg.pet_device_ids)
    copied.saved_param_cache = {k: dict(v) for k, v in cfg.saved_param_cache.items()}
    return copied


def export_config(cfg: AppConfig, path: Path) -> None:
    """Export configuration to a user-chosen JSON file."""
    save_config(cfg, path=path)


def import_config(path: Path) -> AppConfig:
    """Import and sanitize configuration from a JSON file (raises ValueError on invalid format)."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("配置文件格式无效：顶层必须为 JSON 对象")
    valid_fields = AppConfig.__dataclass_fields__.keys()
    filtered = {k: v for k, v in raw.items() if k in valid_fields}
    return AppConfig(**filtered).sanitize()


def reset_config() -> AppConfig:
    """Return a fresh default configuration preserving current auto-start status."""
    cfg = AppConfig()
    cfg.auto_start = is_auto_start_enabled()
    return cfg


def load_config(path: Path | None = None) -> AppConfig:
    cfg_path = path or get_config_path()
    if not cfg_path.exists():
        cfg = AppConfig()
        cfg.auto_start = is_auto_start_enabled()
        return cfg
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        valid_fields = AppConfig.__dataclass_fields__.keys()
        filtered = {k: v for k, v in raw.items() if k in valid_fields}
        cfg = AppConfig(**filtered).sanitize()
        return cfg
    except Exception:
        return AppConfig()


def save_config(cfg: AppConfig, path: Path | None = None) -> None:
    cfg.sanitize()
    cfg_path = path or get_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(asdict(cfg), ensure_ascii=False, indent=2), encoding="utf-8")


def build_startup_command() -> str:
    if getattr(sys, "frozen", False):
        exe_path = Path(sys.executable).resolve()
        return f'"{exe_path}" --minimized'

    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    runner = pythonw if pythonw.exists() else exe
    entry = Path(__file__).resolve().parent.parent / "app.py"
    return f'"{runner}" "{entry}" --minimized'


def is_auto_start_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, RUN_VALUE_NAME)
            return bool(value)
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_auto_start(enabled: bool) -> tuple[bool, str]:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_REG_PATH,
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_READ,
        ) as key:
            if enabled:
                cmd = build_startup_command()
                winreg.SetValueEx(key, RUN_VALUE_NAME, 0, winreg.REG_SZ, cmd)
                return True, cmd
            try:
                winreg.DeleteValue(key, RUN_VALUE_NAME)
            except FileNotFoundError:
                pass
            return True, ""
    except OSError as exc:
        return False, str(exc)
