import sys

import pytest

if sys.platform != "win32":
    pytest.skip("Windows only", allow_module_level=True)

import windows_integration as windows


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ctrl+alt+l", (0x0003, 0x4C)),
        ("Ctrl + Shift + F9", (0x0006, 0x78)),
        ("win+1", (0x0008, 0x31)),
    ],
)
def test_parse_hotkey(text, expected):
    assert windows.parse_hotkey(text) == expected


@pytest.mark.parametrize("text", ["l", "ctrl+", "ctrl+f25", "strg+l", "ctrl+ä"])
def test_parse_hotkey_rejects_invalid_text(text):
    with pytest.raises(ValueError):
        windows.parse_hotkey(text)


def test_autostart_round_trip():
    name = "LoL Settings Lock Test"
    assert not windows.is_autostart_enabled(name)
    windows.set_autostart(name, True)
    assert windows.is_autostart_enabled(name)
    windows.set_autostart(name, False)
    assert not windows.is_autostart_enabled(name)


def test_second_instance_is_detected():
    name = "LolSettingsLockTest"
    assert windows.is_first_instance(name)
    assert not windows.is_first_instance(name)
