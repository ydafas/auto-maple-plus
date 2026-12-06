"""
Central registry for every image template the bot matches against the screen.

All modules load templates through `load()` instead of calling cv2.imread() on a
hard-coded path. Templates are looked up in this order:

    1. assets/<profile>/<name>   (Classic World captures, preferred)
    2. assets/<name>             (original modern-GMS template, fallback)

A template that only exists in the fallback location still loads, but it is recorded
in `fallbacks()` so you can see which ones still need a Classic capture. Run
`python tools/check_templates.py` for a report.
"""

import os
import cv2
from src.common import classic

ASSETS_DIR = 'assets'

# name -> (description, feature flag that needs it, or None if always needed)
REGISTRY = {
    # Minimap and player tracking (required)
    'minimap_tl_template.png': ('Top-left corner of the minimap frame', 'minimap_tracking'),
    'minimap_br_template.png': ('Bottom-right corner of the minimap frame', 'minimap_tracking'),
    'player_template.png': ("Your character's dot on the minimap", 'minimap_tracking'),
    'other_template.png': ("Another player's dot on the minimap", 'other_player_detection'),

    # Watcher scans
    'dead.png': ('Death popup', 'death_detection'),
    'revive.png': ('OK button on the death popup', 'death_detection'),
    'dced.png': ('Disconnect dialog (variant 1)', 'disconnect_detection'),
    'dced2.png': ('Disconnect dialog (variant 2)', 'disconnect_detection'),
    'dced3.png': ('Disconnect dialog (variant 3)', 'disconnect_detection'),

    # Your character's name tag (finds you on screen for monster detection)
    'name_tag.png': ('Your character name tag, white text only', 'auto_explore'),

    # HP/MP bar labels (bars are located from these)
    'hp_label.png': ('The "HP" label above the HP bar', 'auto_potions'),
    'mp_label.png': ('The "MP" label above the MP bar', 'auto_potions'),

    # Login automation
    'Login.png': ('Login screen marker', 'auto_login'),
    'mapleIDField.png': ('Maple ID text field', 'auto_login'),
    'passwordField.png': ('Password text field', 'auto_login'),
    '2ndpwKB.png': ('2nd password keypad marker', 'second_password_keypad'),

    # Modern-only systems
    'rune_template.png': ('Rune on the minimap', 'runes'),
    'rune_buff_template.jpg': ('Rune buff icon', 'runes'),
    'runeCD.png': ('Rune cooldown icon (variant 1)', 'rune_cooldown'),
    'runeCD2.png': ('Rune cooldown icon (variant 2)', 'rune_cooldown'),
    'cursedRune.png': ('Cursed rune debuff', 'cursed_runes'),
    'elite_template.jpg': ('Elite boss warning', 'elite_boss_warning'),
    'LD.png': ('Violetta lie-detector minigame', 'violetta_minigame'),
    'LDwarning.png': ('Lie detector failed warning', 'lie_detector'),
    'ds.png': ('Damage skin numbers', 'no_damage_numbers'),
    'insidecashshop.png': ('Inside the Cash Shop', 'cash_shop_reset'),
    'cashshop.png': ('Cash Shop button', 'cash_shop_reset'),
    'cashtab.png': ('Cash Shop tab', 'cash_shop_reset'),
    'especiaPortal.png': ('Especia portal', 'especia_portal'),
    'poloPortal.png': ('Polo portal', 'polo_portal'),
    'mushbuff.png': ('Mushroom EXP buff icon (variant 1)', 'exp_coupon_buffs'),
    'mushbuff2.png': ('Mushroom EXP buff icon (variant 2)', 'exp_coupon_buffs'),
}

_cache = {}
_fallbacks = set()
_missing = set()


def path_for(name, profile=None):
    """Returns the path that NAME would load from, or None if it exists nowhere."""

    profile = profile or classic.PROFILE
    preferred = os.path.join(ASSETS_DIR, profile, name)
    if os.path.isfile(preferred):
        return preferred
    fallback = os.path.join(ASSETS_DIR, name)
    if os.path.isfile(fallback):
        return fallback
    return None


def load(name, flags=cv2.IMREAD_GRAYSCALE, required=False):
    """
    Loads template NAME for the active profile.
    :param name:        File name of the template, e.g. 'player_template.png'.
    :param flags:       cv2.imread flags; grayscale by default.
    :param required:    Raise FileNotFoundError instead of returning None when missing.
    :return:            The image as a numpy array, or None if it does not exist.
    """

    key = (name, flags)
    if key in _cache:
        return _cache[key]

    path = path_for(name)
    image = cv2.imread(path, flags) if path else None
    if image is None:
        _missing.add(name)
        if required:
            raise FileNotFoundError(
                f"Required template '{name}' was not found in "
                f"{os.path.join(ASSETS_DIR, classic.PROFILE)} or {ASSETS_DIR}. "
                f"See assets/classic/README.md for how to capture it."
            )
    elif os.path.dirname(path) == ASSETS_DIR:
        _fallbacks.add(name)

    _cache[key] = image
    return image


def fallbacks():
    """Templates that loaded from the old modern-GMS location instead of the profile folder."""

    return sorted(_fallbacks)


def missing():
    """Templates that could not be found at all."""

    return sorted(_missing)


def report():
    """
    Builds a status line for every registered template whose feature is enabled.
    :return:    A list of (name, status, description) tuples, where status is one of
                'classic', 'fallback' or 'missing'.
    """

    rows = []
    for name, (description, feature) in REGISTRY.items():
        if feature and not classic.enabled(feature):
            continue
        path = path_for(name)
        if path is None:
            status = 'missing'
        elif os.path.dirname(path) == ASSETS_DIR:
            status = 'fallback'
        else:
            status = 'classic'
        rows.append((name, status, description))
    return rows


def clear_cache():
    """Forgets loaded templates so new captures are picked up (used by tests and recalibration)."""

    _cache.clear()
    _fallbacks.clear()
    _missing.clear()
