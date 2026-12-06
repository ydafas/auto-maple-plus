# Classic World templates

The bot finds things on screen by matching small image crops ("templates") against
screenshots of the game. The templates that shipped with Auto Maple were cut from
modern MapleStory. Classic World's UI can look different, so each template needs a
fresh capture from Classic World before the bot can rely on it.

Templates in this folder are used first. Anything missing here falls back to the old
file in `assets/`. Check the status of every template with:

```
python tools/check_templates.py
```

## Before you capture

- Play in **windowed mode** at the resolution you will bot at, with UI scale left at its
  default. Templates only match at the size they were captured.
- Capture with the Windows Snipping Tool (Win+Shift+S) or a full-window screenshot that
  you crop in an image editor. Save as **PNG**, never JPG.
- Crop tightly around the element, with no extra background.
- Use the exact file name in the table, so it replaces the old template.

## Captured

These were cut from `screenshots/deep_forest.png` (level 17 Magician, windowed
client about 1366x768) and match it exactly:

| File | What it is |
|---|---|
| `minimap_tl_template.png` | Frame band just above the map area (below the map name) |
| `minimap_br_template.png` | Frame just below and right of the map area |
| `player_template.png` | Your character's yellow dot on the minimap |
| `hp_label.png`, `mp_label.png` | The "HP" and "MP" labels; the bars are found from these |

If you change resolution or UI size, recapture these at the new size.

## Recommended

| File | What to crop |
|---|---|
| `other_template.png` | Another player's dot on the minimap |
| `dead.png` | Part of the death popup |
| `revive.png` | The OK button on the death popup |
| `dced.png`, `dced2.png`, `dced3.png` | The disconnect dialog (one or more variants) |
| `Login.png` | Something unique on the login screen |
| `mapleIDField.png` | The Maple ID text box on the login screen |
| `passwordField.png` | The password text box on the login screen |

Modern-only features (runes, Cash Shop reset, EXP coupons and so on) are switched off in
`src/common/classic.py`. If you confirm one exists in Classic World, turn it on there and
capture its templates too; `tools/check_templates.py` will list them.

## Test screenshots

Put a few **full game-window** screenshots in `screenshots/`, each showing the minimap
with your character on it (different maps help). Then:

```
python tools/detect_screenshot.py assets/classic/screenshots/<file>.png
python -m pytest tests/test_screenshots.py
```

The first command saves a `_detected.png` copy with the minimap outlined in yellow and
your dot circled in red. If the yellow box is offset from the real minimap, adjust
`TL_OFFSET` and `BR_OFFSET` in `src/detection/minimap.py`.
Delete the `_detected.png` files afterwards (they are not needed in the repo).
