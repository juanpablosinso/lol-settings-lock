"""End-to-end check of the built EXE on Windows: python tests/smoke_exe.py <exe>

Starts the EXE with throwaway settings files, then locks and unlocks them with
a real left-click message to the tray window and with the real hotkey.
"""

import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

from pystray._util import win32

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from settings_files import LOCKED, SETTINGS_FILE_NAMES, UNLOCKED, SettingsFiles

WM_LBUTTONUP = 0x0202
KEYEVENTF_KEYUP = 0x0002
HOTKEY_KEYS = (0x11, 0x12, 0x4C)  # ctrl, alt, L

user32 = ctypes.WinDLL("user32")


def wait_for(description, condition, seconds=30):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            print(f"[smoke] ok: {description}")
            return
        time.sleep(0.2)
    raise SystemExit(f"[smoke] FAILED: {description}")


def find_tray_windows():
    handles = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def collect(handle, _):
        class_name = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(handle, class_name, 256)
        if class_name.value.startswith("lol_settings_lock"):
            handles.append(handle)
        return True

    user32.EnumWindows(collect, 0)
    return handles


def click_tray_icon():
    # pystray creates the icon window and a menu window, only the first one reacts.
    for handle in find_tray_windows():
        user32.PostMessageW(wintypes.HWND(handle), win32.WM_NOTIFY, 0, WM_LBUTTONUP)


def press_hotkey():
    for key in HOTKEY_KEYS:
        user32.keybd_event(key, 0, 0, 0)
    for key in reversed(HOTKEY_KEYS):
        user32.keybd_event(key, 0, KEYEVENTF_KEYUP, 0)


def main(exe):
    root = Path(tempfile.mkdtemp())
    config_dir = root / "Config"
    config_dir.mkdir()
    for name in SETTINGS_FILE_NAMES:
        (config_dir / name).write_text("test")
    app_dir = root / "LolSettingsLock"
    app_dir.mkdir()
    (app_dir / "config.json").write_text(json.dumps({"config_dir": str(config_dir)}))
    files = SettingsFiles(config_dir, app_dir / "backups")

    process = subprocess.Popen([exe], env=os.environ | {"APPDATA": str(root)})
    try:
        wait_for("first backup created", lambda: len(files.list_backups()) == 1)
        time.sleep(2)  # hotkey thread
        click_tray_icon()
        wait_for("click locks", lambda: files.state() == LOCKED)
        click_tray_icon()
        wait_for("click unlocks", lambda: files.state() == UNLOCKED)
        press_hotkey()
        wait_for("hotkey locks", lambda: files.state() == LOCKED)
        press_hotkey()
        wait_for("hotkey unlocks", lambda: files.state() == UNLOCKED)
        second = subprocess.run([exe], env=os.environ | {"APPDATA": str(root)}, timeout=30)
        assert second.returncode == 0
        assert process.poll() is None
        print("[smoke] ok: second start exits, first keeps running")
    finally:
        # /T: the onefile EXE runs the app in a child process
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], check=False)


if __name__ == "__main__":
    main(sys.argv[1])
