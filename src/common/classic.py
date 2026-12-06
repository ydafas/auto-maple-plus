"""
Game profile for MapleStory Classic World.

Auto Maple was written for modern (post-Big Bang) Global MapleStory. This fork targets
Classic World only, so every feature that depends on a modern-only game system is listed
here and can be switched on or off in one place.

Defaults are conservative: anything that is not confirmed to exist in Classic World is
OFF. If you confirm in game that a system exists (for example, runes), flip its flag to
True and capture the matching template into assets/classic/ (see assets/classic/README.md).
"""

# Name of the active profile. Templates are loaded from assets/<PROFILE>/ first.
PROFILE = 'classic'

# Title of the game window used for screen capture.
WINDOW_TITLE = 'MapleStory'

# Executable name used by the GDI capture helper (rune solver screenshots).
GAME_EXECUTABLE = 'MapleStory.exe'

FEATURES = {
    # Core features: these work in any version of the game.
    'minimap_tracking': True,       # Player position from the minimap (required)
    'other_player_detection': True, # Count other players on the minimap ("stage fright")
    'chat_detection': True,         # Alert when white (GM/whisper) text appears in chat
    'stationary_detection': True,   # Alert when the character stops moving
    'death_detection': True,        # Detect the death popup
    'disconnect_detection': True,   # Detect the disconnect dialog
    'auto_login': True,             # Login automation (still needs its toggle in the Automation tab)
    'pet_feeding': True,            # Press the pet food key on an interval
    'auto_explore': True,           # Explore mode: learned maps + monster detection (Maps & Explore tab)
    'auto_potions': True,           # Drink potions from HP/MP bar readings (set up in Skills & Potions)

    # Modern-only systems: OFF until confirmed in Classic World.
    'runes': False,                 # Rune detection and arrow-key solving (added 2015)
    'cursed_runes': False,
    'rune_cooldown': False,
    'exp_coupon_buffs': False,      # 2x coupons, Mushroom buff, Gold Pot, Wealth Acquisition
    'cash_shop_reset': False,       # Enter the Cash Shop on a timer to reset the DC timer
    'second_password_keypad': False,  # On-screen 2nd-password keypad (PIC)
    'violetta_minigame': False,
    'lie_detector': False,          # Lie detector existed pre-Big Bang; enable once templated
    'no_damage_numbers': False,     # Depends on a modern damage-skin template
    'especia_portal': False,
    'polo_portal': False,
    'elite_boss_warning': False,
}


def enabled(feature):
    """Returns True if FEATURE is switched on for the active profile."""

    if feature not in FEATURES:
        raise KeyError(f"Unknown feature flag '{feature}'. Add it to src/common/classic.py.")
    return FEATURES[feature]
