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
9. Skill/potion profiles with a 'Skills & Potions' GUI tab, a profile-driven command
   book (`classic_profile.py`), HP/MP bar reading and an auto-potion thread. The default
   profile is a level ~20 Classic Magician.
10. Explore mode: maps recognized by minimap fingerprint and learned by walking them
   (F8), platforms and moves saved in `resources/maps/`, motion-based monster detection,
   patrol/attack/travel loop, 'Maps & Explore' tab.
11. Offline tests and tools (`tools/check_templates.py`, `tools/detect_screenshot.py`).

## Still needed (requires the live game)

1. **Capture the remaining Classic templates** (death popup, disconnect dialog, login
   screen, other players' minimap dots). The minimap, player dot and HP/MP labels are
   done and verified against `assets/classic/screenshots/deep_forest.png`.
2. **Test minimap tracking live**: offsets were set from a screenshot; confirm the
   minimap outline in the bot's main view lines up while moving between maps.
3. **Confirm which systems exist in Classic World** and flip flags in
   `src/common/classic.py` accordingly (lie detector, runes, Cash Shop and so on).
4. **Check HP/MP readings live** with "Read bars now" (bars are found automatically
   from their labels). Confirmed on a real screenshot: MP 72/617 reads 11%, and the
   empty part of the bar is gray (#B9B9B9).
5. **Verify skill durations** (Magic Guard is a placeholder) from in-game tooltips.
6. **Record routines and layouts** for Classic maps in `resources/routines/` and
   `resources/layouts/`.
7. **Tune Explore mode live**: attack reach for your skills, and whether scenery
   animation on some maps causes false targets (raise 'Smallest monster').
8. **Confirm the auto-login flow** (world list order, channel count) on Classic's
   login screens, then adjust `CHANNEL_COUNT` / `CHANNELS_PER_ROW` in
   `src/modules/automation.py`.
