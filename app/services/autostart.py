"""Start-with-Windows support via the per-user Run registry key."""
from __future__ import annotations

import sys
from pathlib import Path

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows
    winreg = None  # type: ignore

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "MomentumHabitTracker"


def _launch_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    entry = Path(__file__).resolve().parent.parent.parent / "run.py"
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else Path(sys.executable)
    return f'"{exe}" "{entry}" --minimized'


def is_enabled() -> bool:
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, VALUE_NAME)
            return True
    except OSError:
        return False


def enable() -> bool:
    if winreg is None:
        return False
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, _launch_command())
        return True
    except OSError:
        return False


def disable() -> bool:
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, VALUE_NAME)
        return True
    except OSError:
        return False


def set_enabled(enabled: bool) -> bool:
    return enable() if enabled else disable()


def create_desktop_shortcut() -> str:
    """Creates a Desktop shortcut to this application using a small VBScript."""
    import os
    import subprocess
    import tempfile

    desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
    link = desktop / "Momentum.lnk"
    if getattr(sys, "frozen", False):
        target = Path(sys.executable)
        args = ""
        workdir = str(target.parent)
    else:
        entry = Path(__file__).resolve().parent.parent.parent / "run.py"
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        target = pythonw if pythonw.exists() else Path(sys.executable)
        args = f'"{entry}"'
        workdir = str(entry.parent)
    icon = Path(workdir) / "assets" / "icon.ico"
    icon_line = f'shortcut.IconLocation = "{icon}"' if icon.exists() else ""
    script = (
        f'Set shortcut = CreateObject("WScript.Shell").CreateShortcut("{link}")\n'
        f'shortcut.TargetPath = "{target}"\n'
        f'shortcut.Arguments = "{args}"\n'
        f'shortcut.WorkingDirectory = "{workdir}"\n'
        f'shortcut.Description = "Momentum - Habit Tracker & Daily Planner"\n'
        f'{icon_line}\n'
        f'shortcut.Save\n'
    )
    with tempfile.NamedTemporaryFile("w", suffix=".vbs", delete=False,
                                     encoding="utf-8") as fh:
        fh.write(script)
        path = fh.name
    try:
        subprocess.run(["cscript", "//nologo", path], check=False,
                       capture_output=True, creationflags=0x08000000)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    return str(link) if link.exists() else ""
