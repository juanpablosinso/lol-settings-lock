"""Windows specific parts: global hotkey, autostart, single instance, error box."""

import ctypes
import subprocess
import sys
import winreg
from ctypes import wintypes
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

MODIFIERS = {"alt": 0x0001, "ctrl": 0x0002, "shift": 0x0004, "win": 0x0008}
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
VK_F1 = 0x70
ERROR_ALREADY_EXISTS = 183
MB_ICONERROR = 0x10

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


def parse_hotkey(text):
    """Turns "ctrl+alt+l" into the (modifiers, virtual key) RegisterHotKey expects."""
    *modifier_names, key = [part.strip().lower() for part in text.split("+")]
    if not modifier_names or any(name not in MODIFIERS for name in modifier_names):
        raise ValueError(f'Invalid hotkey "{text}": use ctrl, alt, shift or win plus a key.')
    modifiers = 0
    for name in modifier_names:
        modifiers |= MODIFIERS[name]
    if len(key) == 1 and key.isascii() and key.isalnum():
        return modifiers, ord(key.upper())
    if key[:1] == "f" and key[1:].isdecimal() and 1 <= int(key[1:]) <= 24:
        return modifiers, VK_F1 + int(key[1:]) - 1
    raise ValueError(f'Invalid hotkey "{text}": the key must be a letter, a digit or F1 to F24.')


def listen_for_hotkey(text, on_pressed):
    """Blocks and calls on_pressed on every press. Run it in its own thread.

    RegisterHotKey only receives this one combination, it is no keyboard hook
    and does not touch the game process.
    """
    modifiers, virtual_key = parse_hotkey(text)
    if not user32.RegisterHotKey(None, 1, modifiers | MOD_NOREPEAT, virtual_key):
        raise OSError(f'Hotkey "{text}" is already used by another program.')
    message = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        if message.message == WM_HOTKEY:
            on_pressed()


def autostart_command():
    if getattr(sys, "frozen", False):  # running as the PyInstaller EXE
        return subprocess.list2cmdline([sys.executable])
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return subprocess.list2cmdline([str(pythonw), str(Path(sys.argv[0]).resolve())])


def is_autostart_enabled(app_name):
    """False as well if the entry points to an old location of the program."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, app_name)[0] == autostart_command()
    except FileNotFoundError:
        return False


def set_autostart(app_name, enabled):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, autostart_command())
        else:
            winreg.DeleteValue(key, app_name)


def is_first_instance(app_name):
    """The mutex stays open until the process ends."""
    kernel32.CreateMutexW(None, False, f"Local\\{app_name}")
    return ctypes.get_last_error() != ERROR_ALREADY_EXISTS


def show_error(app_name, message):
    user32.MessageBoxW(None, message, app_name, MB_ICONERROR)
