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
src/common/skill_profile.py Skill/potion profiles (resources/profiles/*.json) + skill timers
src/common/map_db.py        Learned maps (resources/maps/*.json): minimap fingerprints, platforms, links, paths
src/common/map_learner.py   Turns recorded player positions into platforms and links
src/common/config.py        Shared global state and flags
src/common/settings.py      Routine-tunable settings
src/detection/minimap.py    Pure minimap/player detection (testable offline)
src/detection/bars.py       Pure HP/MP bar reading (testable offline)
src/modules/potions.py      Auto-potion thread driven by the active profile
src/detection/monsters.py   Name-tag player locator + motion-based monster detection
src/modules/explorer.py     Explore mode (patrol, travel between platforms, attack) + learning
src/gui/maps/main.py        'Maps & Explore' tab
src/gui/skills/main.py      'Skills & Potions' tab that edits profiles
src/modules/capture.py      Screen capture loop (Windows only)
src/modules/bot.py          Routine interpreter loop
src/modules/watcher.py      Screen scans -> config flags
src/modules/watcher_scan_table.py  Scan definitions, each tied to a feature flag
src/modules/notifier.py     Discord webhook alerts
src/modules/automation.py   Auto-login / 2nd password / revive
src/runesolvercore/         Rune + Cash Shop helpers (only imported when enabled)
src/routine/                Routine and layout engine (components.Move etc.)
src/gui/                    Tkinter GUI
resources/command_books/    classic_profile.py (skills from the profile; preferred) and
                            classic_explorer.py (fixed keys, template for custom books)
resources/profiles/         Skill/potion profiles; classic_magician.json is the default
resources/maps/             Learned maps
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
- Skills and potions belong in profiles, not hard-coded in command books.
- Press keys only through `src.common.vkeys` (`press`, `key_down`, `key_up`, `click`).
- Windows-only imports (`ctypes.windll`, `winsound`, `win32com`, `pyautogui`) must stay
  out of modules that tests import (`src/common/*`, `src/detection/*`).
