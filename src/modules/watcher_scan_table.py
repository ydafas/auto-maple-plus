"""
Screen scans run by the Watcher every tick while the bot is enabled.

Previously this file lived in the `resources` git submodule, which the bot re-downloaded
from GitHub on every start. It is now part of this repo.

Each entry:
    image       Template file name (loaded through src.common.templates)
    flag        Attribute on src.common.config set to True when the condition holds
    threshold   Seconds the condition must hold before the flag is raised
    invert      True = raise the flag when the image is NOT on screen
    feature     Feature flag in src.common.classic that must be on for the scan to run
    match       Minimum template-match score (0-1)
"""

SCANS = {
    'CharacterDead': {
        'image': 'dead.png', 'flag': 'character_dead',
        'threshold': 0, 'invert': False, 'feature': 'death_detection', 'match': 0.8,
    },
    'CursedRune': {
        'image': 'cursedRune.png', 'flag': 'cursed_rune',
        'threshold': 0, 'invert': False, 'feature': 'cursed_runes', 'match': 0.8,
    },
    'ViolettaLieDetector': {
        'image': 'LD.png', 'flag': 'violetta_minigame',
        'threshold': 0, 'invert': False, 'feature': 'violetta_minigame', 'match': 0.8,
    },
    'LieDetectorFailed': {
        'image': 'LDwarning.png', 'flag': 'lie_detector_failed',
        'threshold': 0, 'invert': False, 'feature': 'lie_detector', 'match': 0.8,
    },
    'NoDamageNumbers': {
        'image': 'ds.png', 'flag': 'no_damage_numbers',
        'threshold': 8, 'invert': True, 'feature': 'no_damage_numbers', 'match': 0.8,
    },
    'StuckInCS': {
        'image': 'insidecashshop.png', 'flag': 'stuck_in_cs',
        'threshold': 5, 'invert': False, 'feature': 'cash_shop_reset', 'match': 0.8,
    },
    'EspeciaPortal': {
        'image': 'especiaPortal.png', 'flag': 'especia_portal',
        'threshold': 0, 'invert': False, 'feature': 'especia_portal', 'match': 0.8,
    },
    'PoloPortal': {
        'image': 'poloPortal.png', 'flag': 'polo_portal',
        'threshold': 0, 'invert': False, 'feature': 'polo_portal', 'match': 0.8,
    },
    'Disconnected1': {
        'image': 'dced.png', 'flag': 'game_disconnected',
        'threshold': 0, 'invert': False, 'feature': 'disconnect_detection', 'match': 0.8,
    },
    'Disconnected2': {
        'image': 'dced2.png', 'flag': 'game_disconnected',
        'threshold': 0, 'invert': False, 'feature': 'disconnect_detection', 'match': 0.8,
    },
    'Disconnected3': {
        'image': 'dced3.png', 'flag': 'game_disconnected',
        'threshold': 0, 'invert': False, 'feature': 'disconnect_detection', 'match': 0.8,
    },
}
