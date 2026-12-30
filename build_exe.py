"""Build script generating icons, PyInstaller app bundle, Uninstaller, and Setup installer."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSC_EXE = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")


def _pyinstaller_environment() -> dict[str, str]:
    """Keep unrelated tools on the host PATH from shadowing Qt runtime DLLs."""
    env = os.environ.copy()
    system_root = Path(env.get("SystemRoot", r"C:\Windows"))
    qt_bin = Path(sys.prefix) / "Lib" / "site-packages" / "PyQt6" / "Qt6" / "bin"
    candidates = (
        Path(sys.executable).parent,
        Path(sys.prefix),
        Path(sys.base_prefix),
        system_root / "System32",
        system_root,
        system_root / "System32" / "Wbem",
        qt_bin,
    )
    env["PATH"] = os.pathsep.join(str(path) for path in candidates if path.is_dir())
    return env


def _generate_assets() -> tuple[Path, list[Path]]:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    from src.ui.brand_assets import generate_all_brand_logos
    from src.ui.icons import generate_app_ico

    _app = QApplication.instance() or QApplication([])
    ico_path = ROOT / "assets" / "app_icon.ico"
    generate_app_ico(ico_path)
    brand_files = generate_all_brand_logos(ROOT / "assets" / "brands", size=128)
    print(f"Generated app icon ({ico_path}) and {len(brand_files)} brand PNGs.")
    return ico_path, brand_files


def _run_pyinstaller(ico_path: Path) -> Path:
    dist_dir = ROOT / "dist"
    old_onefile = dist_dir / "PeripheralBatteryMonitor.exe"
    if old_onefile.is_file():
        old_onefile.unlink()
    target_dir = dist_dir / "PeripheralBatteryMonitor"
    if target_dir.exists():
        shutil.rmtree(target_dir)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onedir",
        "--windowed",
        "--noconfirm",
        "--clean",
        "--name=PeripheralBatteryMonitor",
        f"--icon={ico_path}",
        f"--add-data={ROOT / 'assets'};assets",
        "--collect-all=winrt",
        "--hidden-import=PyQt6.QtNetwork",
        "--hidden-import=PyQt6.QtSvg",
        "--hidden-import=pycaw",
        "--hidden-import=pycaw.pycaw",
        "--hidden-import=comtypes",
        "--hidden-import=comtypes.client",
        "--hidden-import=psutil",
        "--hidden-import=winrt.runtime",
        "--hidden-import=winrt.windows.foundation",
        "--hidden-import=winrt.windows.foundation.collections",
        "--hidden-import=winrt.windows.devices.enumeration",
        "--hidden-import=winrt.windows.devices.bluetooth",
        "--hidden-import=winrt.windows.devices.bluetooth.genericattributeprofile",
        "--hidden-import=winrt.windows.storage.streams",
        "--hidden-import=src.backends.protocols.logitech",
        "--hidden-import=src.backends.protocols.razer",
        "--hidden-import=src.backends.protocols.mchose",
        "--hidden-import=src.backends.protocols.compx",
        "--hidden-import=src.backends.protocols.steelseries",
        "--hidden-import=src.backends.protocols.corsair",
        "--hidden-import=src.backends.protocols.hyperx",
        "--hidden-import=src.backends.protocols.asus_rog",
        "--hidden-import=src.backends.protocols.sony",
        "--hidden-import=src.backends.protocols.standard_hid",
        "--hidden-import=src.controls.controller",
        "--hidden-import=src.controls.hid_controls",
        "--hidden-import=src.controls.system_audio",
        "--hidden-import=src.controls.system_input",
        "--hidden-import=src.controls.vendors",
        "--hidden-import=src.controls.vendors.base",
        "--hidden-import=src.controls.vendors.logitech",
        "--hidden-import=src.controls.vendors.razer",
        "--hidden-import=src.controls.vendors.mchose",
        "--hidden-import=src.controls.vendors.compx",
        "--hidden-import=src.controls.vendors.steelseries",
        "--hidden-import=src.controls.vendors.corsair",
        "--hidden-import=src.controls.vendors.hyperx",
        "--hidden-import=src.controls.vendors.asus_rog",
        "--hidden-import=src.core.status",
        "--hidden-import=src.core.history",
        "--hidden-import=src.core.diagnostics",
        "--hidden-import=src.ui.floating_pet",
        "--hidden-import=src.ui.pet_renderer",
        "--hidden-import=src.ui.history_chart",
        "--hidden-import=src.ui.tray",
        "--exclude-module=tkinter",
        "--exclude-module=PIL.ImageTk",
        str(ROOT / "app.py"),
    ]
    print("Running PyInstaller (--onedir)...")
    proc = subprocess.run(cmd, cwd=str(ROOT), env=_pyinstaller_environment())
    if proc.returncode != 0:
        raise RuntimeError(f"PyInstaller failed with exit code {proc.returncode}")
    return target_dir


def _compile_uninstaller(app_dir: Path, ico_path: Path) -> Path:
    if not CSC_EXE.exists():
        raise FileNotFoundError(f"C# compiler not found: {CSC_EXE}")
    out_exe = app_dir / "Uninstall.exe"
    cmd = [
        str(CSC_EXE),
        "/nologo",
        "/optimize+",
        "/codepage:65001",
        "/platform:x64",
        "/target:winexe",
        f"/win32icon:{ico_path}",
        "/reference:System.Windows.Forms.dll",
        "/reference:System.Drawing.dll",
        f"/out:{out_exe}",
        str(ROOT / "installer" / "Uninstall.cs"),
    ]
    print("Compiling Uninstall.exe...")
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"csc.exe Uninstall.cs failed:\n{proc.stdout}\n{proc.stderr}")
    return out_exe


def _zip_payload(app_dir: Path, zip_path: Path) -> Path:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()
    print(f"Compressing payload -> {zip_path} ...")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file_path in sorted(app_dir.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(app_dir)
                zf.write(file_path, arcname=rel.as_posix())
    return zip_path


def _compile_setup(zip_path: Path, ico_path: Path) -> Path:
    setup_exe = ROOT / "dist" / "PeripheralBatteryMonitor_Setup.exe"
    if setup_exe.exists():
        setup_exe.unlink()
    cmd = [
        str(CSC_EXE),
        "/nologo",
        "/optimize+",
        "/codepage:65001",
        "/platform:x64",
        "/target:winexe",
        f"/win32icon:{ico_path}",
        f"/resource:{zip_path},app_payload.zip",
        "/reference:System.Windows.Forms.dll",
        "/reference:System.Drawing.dll",
        "/reference:System.IO.Compression.dll",
        "/reference:System.IO.Compression.FileSystem.dll",
        f"/out:{setup_exe}",
        str(ROOT / "installer" / "Setup.cs"),
    ]
    print("Compiling PeripheralBatteryMonitor_Setup.exe...")
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"csc.exe Setup.cs failed:\n{proc.stdout}\n{proc.stderr}")
    size_mb = setup_exe.stat().st_size / (1024 * 1024)
    print(f"Installer build succeeded: {setup_exe} ({size_mb:.2f} MB)")
    return setup_exe


def main() -> int:
    ico_path, _ = _generate_assets()
    app_dir = _run_pyinstaller(ico_path)
    _compile_uninstaller(app_dir, ico_path)
    zip_path = _zip_payload(app_dir, ROOT / "build" / "app_payload.zip")
    _compile_setup(zip_path, ico_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
