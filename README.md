# LoL Settings Lock

A small Windows tray tool against the League of Legends bug that resets your
settings. It toggles the read-only attribute of the two files that hold them:

- `C:\Riot Games\League of Legends\Config\game.cfg`
- `C:\Riot Games\League of Legends\Config\PersistedSettings.json`

It only changes these files. It does not touch the game process or its memory.

## Installation

Download `LolSettingsLock.exe` from the latest release. Without a release, open
the latest successful run under Actions and download the artifact
`LolSettingsLock` (a ZIP with the EXE). Put the EXE in a permanent folder and
start it. The EXE is not signed, so Windows SmartScreen may warn on
the first start.

## Usage

The icon is a golden L with a padlock, the padlock shows the state:

| Padlock | Meaning |
|---|---|
| Green, closed | Locked, LoL cannot change the settings |
| Orange, open | Unlocked, LoL can save changes |
| Red, open | Only one of the two files is locked |
| Grey, open | Files not found, check `config_dir` |

- **Left-click** the icon: lock or unlock
- **Right-click**: restore a backup, start with Windows, open the folder with
  config and backups, quit

To change settings for good: unlock, change them in LoL, finish the match, lock.

"Start with Windows" creates a task in the Windows Task Scheduler. It starts the
tool 90 seconds after you sign in and with the lowest priority, so it does not
slow down other programs. Once running, the tool uses normal priority.

Windows can hide notifications during a full-screen game. The icon always
shows the real state.

## Backups

Locking saves both files if they have changed since the last backup. The last
10 versions are kept, so a good one is still there if LoL reset the settings
before you locked them. Restoring first backs up the current files and keeps
the lock state. Close LoL before restoring, otherwise it may overwrite the files.

## Configuration

`%APPDATA%\LolSettingsLock\config.json`, read at startup:

| Key | Default | Note |
|---|---|---|
| `config_dir` | `C:/Riot Games/League of Legends/Config` | Use `/` or `\\` |

If you move the EXE, turn "Start with Windows" on again.

## Development

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python lol_settings_lock.py
pytest
python icon.py
python -m PyInstaller --onefile --noconsole --icon icon.ico --name LolSettingsLock lol_settings_lock.py
```

- `settings_files.py`: lock, backup, restore
- `windows_integration.py`: autostart, process priority, single instance
- `icon.py`: draws the tray and EXE icon
- `lol_settings_lock.py`: tray app and menu

GitHub Actions tests and builds the EXE on every push to `main`. A tag like
`v1.2.0`, pushed or created with a release on the GitHub website, also adds the
EXE to that release.
