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


@dataclass
class AppConfig:
    poll_interval_sec: int = 15
    low_battery_threshold: int = 20
    enable_low_battery_notify: bool = True
    close_to_tray: bool = True
    start_minimized: bool = False
    auto_start: bool = False
    show_wired_without_battery: bool = True
    theme: str = "dark"  # "dark" | "light"
    tray_mode: str = "lowest"  # "lowest" | "pinned"
    pinned_device_id: str = ""
    custom_names: dict[str, str] = field(default_factory=dict)
    custom_icons: dict[str, str] = field(default_factory=dict)
    device_low_thresholds: dict[str, int] = field(default_factory=dict)

    def sanitize(self) -> "AppConfig":
        self.poll_interval_sec = max(5, min(300, int(self.poll_interval_sec)))
        self.low_battery_threshold = max(5, min(50, int(self.low_battery_threshold)))
        if self.theme not in ("dark", "light"):
            self.theme = "dark"
        if self.tray_mode not in ("lowest", "pinned"):
            self.tray_mode = "lowest"
        if not isinstance(self.custom_names, dict):
            self.custom_names = {}
        if not isinstance(self.custom_icons, dict):
            self.custom_icons = {}
        if not isinstance(self.device_low_thresholds, dict):
            self.device_low_thresholds = {}
        return self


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
