# AGENTS.md

Notes for AI coding agents (OpenHands and others) working in this repo.

## Rules

- **Classic World only.** This fork targets MapleStory Classic World. Do not add
  support for modern (post-Big Bang) GMS systems.
- **Never run the bot** (`main.py`). It needs Windows, the game, and sends real key
  presses. Verify changes with `python -m pytest` and the tools in `tools/`.
- **Never store secrets in files.** Login secrets go through `src/common/credentials.py`.
- **Never download or execute remote code at runtime.** No git pulls or submodule
  updates from the app.
- Work on a branch, never directly on `main`. Keep commits small and focused.

## Layout

```
main.py                     Starts Bot, Capture, Notifier, Watcher, Listener, then the GUI
src/common/classic.py       Profile + FEATURES flags (modern-only systems default off)
src/common/templates.py     Template registry: assets/classic/ first, then assets/
src/common/vkeys.py         Key/mouse input (Interception if installed, else SendInput)
src/common/credentials.py   Secrets in the OS credential store (keyring)
src/common/config.py        Shared global state and flags
src/common/settings.py      Routine-tunable settings
src/detection/minimap.py    Pure minimap/player detection (testable offline)
src/modules/capture.py      Screen capture loop (Windows only)
src/modules/bot.py          Routine interpreter loop
src/modules/watcher.py      Screen scans -> config flags
src/modules/watcher_scan_table.py  Scan definitions, each tied to a feature flag
src/modules/notifier.py     Discord webhook alerts
src/modules/automation.py   Auto-login / 2nd password / revive
src/runesolvercore/         Rune + Cash Shop helpers (only imported when enabled)
src/routine/                Routine and layout engine (components.Move etc.)
src/gui/                    Tkinter GUI
resources/command_books/    Command books (classic_explorer.py is the Classic template)
resources/routines/, layouts/, keybindings/   User data
assets/classic/             Classic World templates + screenshots/ for offline tests
tools/                      check_templates.py, detect_screenshot.py
tests/                      pytest suite, runs on Linux or Windows without the game
docs/CLASSIC_PLAN.md        Audit, what's done, what still needs the live game
```

## Commands

```
python -m pip install -r requirements.txt pytest
python -m pytest                       # offline test suite
python tools/check_templates.py        # template status for enabled features
python tools/detect_screenshot.py PATH # run minimap detection on a screenshot
```

## Conventions

- Load images only through `templates.load(name)`; register new templates in
  `templates.REGISTRY` with the feature flag that needs them.
- Gate any feature that depends on a game system with `classic.enabled('<flag>')`.
- Press keys only through `src.common.vkeys` (`press`, `key_down`, `key_up`, `click`).
- Windows-only imports (`ctypes.windll`, `winsound`, `win32com`, `pyautogui`) must stay
  out of modules that tests import (`src/common/*`, `src/detection/*`).
