# Classic World overhaul: audit and plan

Goal: retarget this fork of Auto Maple to MapleStory Classic World (pre-Big Bang
gameplay) and drop modern-GMS support.

## Module audit

| Module | Role | Modern-GMS dependency | Decision |
|---|---|---|---|
| `main.py` | Starts all modules | None | Keep |
| `src/modules/capture.py` | Screen capture, minimap calibration, player position | Minimap/player templates | Adapt: templates via registry, detection moved to `src/detection/minimap.py` |
| `src/modules/bot.py` | Runs routines, pets, EXP buffs, Cash Shop reset, runes | EXP coupons, Cash Shop, runes; `git` submodule updater | Adapt: features behind flags; updater removed |
| `src/modules/watcher.py` | Raises flags from screen scans | Rune, cursed rune, Violetta, Especia, damage-skin templates; scan table imported from the `resources` submodule | Adapt: scan table vendored, each scan tied to a feature flag |
| `src/modules/notifier.py` | Discord webhook alerts | None (webhook is user-supplied) | Keep |
| `src/modules/automation.py` | Auto-login, 2nd password, revive | Modern world names; secrets read from plain text | Adapt: world by position, secrets from credential store |
| `src/modules/listener.py` | Hotkeys | None | Keep |
| `src/runesolvercore/` | Rune arrow solver, Cash Shop entry, GDI capture DLL | Runes and Cash Shop | Keep, but only imported when its feature is on |
| `src/routine/`, `src/command_book/` | Routine interpreter, command-book loader | Used `interception` directly | Adapt: use `src/common/vkeys.py` |
| `src/gui/menu/update.py` | Menu to re-download submodules | Network code fetch | Remove |
| `resources` submodule | Command books for modern classes (Adele, Kanna, Demon Avenger) | Modern classes; re-downloaded on every launch | Replace with an in-repo folder and a Classic command book |
| `requirements.txt` | Dependencies | Duplicate, conflicting pins | Rewrite as one pinned set |

## Done in this branch

1. Normalized line endings (pure whitespace commit).
2. `src/common/classic.py`: profile and feature flags. Modern-only systems default off.
3. `src/common/templates.py`: one registry for every template, loading
   `assets/classic/` first with fallback reporting.
4. `src/common/vkeys.py`: input with Interception when available, SendInput otherwise;
   same API as upstream so old command books still work.
5. `src/common/credentials.py`: login secrets in Windows Credential Manager, with
   automatic migration away from plain-text `.settings`.
6. Removed start-up code download (submodule updater and Update menu); `resources/` is
   now part of the repo.
7. `resources/command_books/classic_explorer.py`: generic Classic command book.
8. Fixed fork bugs found during the audit: the watcher imported a scan table that
   disappeared whenever the start-up updater reset `resources` to upstream `main`;
   three disconnect scans overwrote one another's flag; `press(..., down_time=...)`
   calls broke with the Interception backend; the channel picker could compute an
   impossible row; the revive helper crashed when the button was not on screen.
9. Offline tests and tools (`tools/check_templates.py`, `tools/detect_screenshot.py`).

## Still needed (requires the live game)

1. **Capture Classic templates** listed in `assets/classic/README.md`. Until then the
   bot uses modern templates that may not match Classic's UI.
2. **Check minimap border offsets** in `src/detection/minimap.py` with
   `tools/detect_screenshot.py`.
3. **Confirm which systems exist in Classic World** and flip flags in
   `src/common/classic.py` accordingly (lie detector, runes, Cash Shop and so on).
4. **Write class-specific command books** by copying `classic_explorer.py`.
5. **Record routines and layouts** for Classic maps in `resources/routines/` and
   `resources/layouts/`.
6. **Confirm the auto-login flow** (world list order, channel count) on Classic's
   login screens, then adjust `CHANNEL_COUNT` / `CHANNELS_PER_ROW` in
   `src/modules/automation.py`.
