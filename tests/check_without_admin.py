"""CI check that the autostart task needs no administrator rights.

Run it with a restricted token, it writes "ok" or the error to the given file.
"""

import ctypes
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import windows_integration as windows

TASK_NAME = "LoL Settings Lock Restricted Test"

try:
    assert not ctypes.windll.shell32.IsUserAnAdmin(), "still running as administrator"
    windows.set_autostart(TASK_NAME, True)
    assert windows.is_autostart_enabled(TASK_NAME)
    windows.set_autostart(TASK_NAME, False)
    outcome = "ok"
except Exception:
    outcome = traceback.format_exc()
Path(sys.argv[1]).write_text(outcome, encoding="utf-8")
