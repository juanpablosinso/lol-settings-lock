"""End-to-end check of the built EXE on Windows: python tests/smoke_exe.py <exe>

Starts the EXE with throwaway settings files and lowest priority, then locks and
unlocks them with a real left-click message to the tray window. Afterwards the
autostart task starts the EXE. Meant for CI, it uses the real user profile there.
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
import windows_integration as windows
from settings_files import LOCKED, SETTINGS_FILE_NAMES, UNLOCKED, SettingsFiles

WM_LBUTTONUP = 0x0202
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TASK_NAME = "LoL Settings Lock Smoke Test"

user32 = ctypes.WinDLL("user32")
kernel32 = ctypes.WinDLL("kernel32")
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.GetPriorityClass.argtypes = (wintypes.HANDLE,)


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


def tray_process_priority():
    process_id = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(find_tray_windows()[0]), ctypes.byref(process_id))
    process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, process_id)
    return kernel32.GetPriorityClass(process)


def check_autostart_task(exe):
    # Pretend to be the EXE, so the real code creates the task for it.
    sys.frozen, sys.executable = True, exe
    windows.set_autostart(TASK_NAME, True)
    try:
        assert windows.is_autostart_enabled(TASK_NAME)
        subprocess.run(["schtasks", "/Run", "/TN", TASK_NAME], check=True)
        wait_for("task starts the EXE", find_tray_windows)
        wait_for(
            "started by the task: back to normal priority",
            lambda: tray_process_priority() == subprocess.NORMAL_PRIORITY_CLASS,
        )
    finally:
        subprocess.run(["taskkill", "/F", "/IM", Path(exe).name], check=False)
        windows.set_autostart(TASK_NAME, False)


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

    process = subprocess.Popen(
        [exe],
        env=os.environ | {"APPDATA": str(root)},
        creationflags=subprocess.IDLE_PRIORITY_CLASS,
    )
    try:
        wait_for("first backup created", lambda: len(files.list_backups()) == 1)
        wait_for(
            "back to normal priority",
            lambda: tray_process_priority() == subprocess.NORMAL_PRIORITY_CLASS,
        )
        click_tray_icon()
        wait_for("click locks", lambda: files.state() == LOCKED)
        click_tray_icon()
        wait_for("click unlocks", lambda: files.state() == UNLOCKED)
        second = subprocess.run([exe], env=os.environ | {"APPDATA": str(root)}, timeout=30)
        assert second.returncode == 0
        assert process.poll() is None
        print("[smoke] ok: second start exits, first keeps running")
    finally:
        # /T: the onefile EXE runs the app in a child process
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], check=False)

    wait_for("first run ended", lambda: not find_tray_windows())
    check_autostart_task(exe)


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
