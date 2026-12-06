"""
Generic command book for MapleStory Classic World explorers (Warrior, Magician, Bowman,
Thief, Pirate).

Classic World has no Flash Jump spam or modern mobility skills for most classes, so this
book walks and jumps by default. If your class has a movement skill (for example a
Magician's Teleport), bind it to MOVE_SKILL in Settings > Keybindings and it is used
for horizontal and upward movement instead of jumping.

Copy this file to make a class-specific book (e.g. resources/command_books/cleric.py),
then rename the keys and add commands for your skills.

Leave a key empty in Settings > Keybindings to switch that action off.

Routine commands provided:
    Attack(direction, attacks=1, repetitions=1)    e.g.  attack, left, 3
    Skill(key_name, presses=1)                      e.g.  skill, SKILL_2, 2
    Hop(direction='none')     jumps in place or towards a direction (e.g. hop, left)
    Move/Adjust come from Auto Maple; Buff runs on its own timer.
"""

import time
import math
from src.common import config, settings, utils
from src.routine.components import Command
from src.common.vkeys import press, key_down, key_up


# Key mappings. Change them in the bot's Settings > Keybindings tab.
class Key:
    # Movement
    JUMP = 'alt'
    MOVE_SKILL = ''         # Teleport or similar. Empty = walk and jump instead.

    # Attacks
    ATTACK = 'ctrl'         # Main attack skill
    SKILL_2 = ''            # Optional second attack skill

    # Buffs (pressed every BUFF_COOLDOWN seconds, set in Settings)
    BUFF_1 = ''
    BUFF_2 = ''
    BUFF_3 = ''

    # Consumables
    HP_POTION = ''
    MP_POTION = ''


def _bound(key):
    """Returns True if KEY has a key bound to it."""

    return bool(key) and str(key).strip() != ''


#########################
#       Commands        #
#########################
def step(direction, target):
    """
    Performs one movement step in DIRECTION towards TARGET. Auto Maple's Move command
    already holds the arrow key for DIRECTION while this runs, so this function only
    presses the jump or movement-skill key.
    """

    if config.stage_fright and direction != 'up' and utils.bernoulli(0.75):
        time.sleep(utils.rand_float(0.1, 0.3))

    if direction == 'down':
        # Down is held, so jumping drops through the platform below
        press(Key.JUMP, 1, down_time=0.1)
        time.sleep(0.3)
    elif direction == 'up':
        # Up is held, so a jump catches a rope or ladder (or teleports up)
        if _bound(Key.MOVE_SKILL):
            press(Key.MOVE_SKILL, 1)
        else:
            press(Key.JUMP, 1)
            time.sleep(0.6)
    elif _bound(Key.MOVE_SKILL):
        press(Key.MOVE_SKILL, 1)
    else:
        press(Key.JUMP, 1)
        time.sleep(0.15)


class Adjust(Command):
    """Fine-tunes the player's position with short walks and small hops."""

    def __init__(self, x, y, max_steps=5):
        super().__init__(locals())
        self.target = (float(x), float(y))
        self.max_steps = settings.validate_nonnegative_int(max_steps)

    def main(self):
        counter = self.max_steps
        toggle = True
        error = utils.distance(config.player_pos, self.target)
        threshold = settings.adjust_tolerance / math.sqrt(2)
        while config.enabled and counter > 0 and error > settings.adjust_tolerance:
            if toggle:
                d_x = self.target[0] - config.player_pos[0]
                if abs(d_x) > threshold:
                    arrow = 'left' if d_x < 0 else 'right'
                    key_down(arrow)
                    walk_counter = 0
                    while config.enabled and walk_counter < 60 and \
                            abs(self.target[0] - config.player_pos[0]) > threshold and \
                            (self.target[0] - config.player_pos[0] < 0) == (d_x < 0):
                        time.sleep(0.05)
                        walk_counter += 1
                    key_up(arrow)
                    counter -= 1
            else:
                d_y = self.target[1] - config.player_pos[1]
                if abs(d_y) > threshold:
                    arrow = 'up' if d_y < 0 else 'down'
                    key_down(arrow)
                    time.sleep(0.05)
                    step(arrow, self.target)
                    key_up(arrow)
                    counter -= 1
            error = utils.distance(config.player_pos, self.target)
            toggle = not toggle


class Buff(Command):
    """Presses each bound buff key once every BUFF_COOLDOWN seconds."""

    def __init__(self):
        super().__init__(locals())
        self.buff_time = 0

    def main(self):
        now = time.time()
        if self.buff_time == 0 or now - self.buff_time > settings.buff_cooldown:
            for key in (Key.BUFF_1, Key.BUFF_2, Key.BUFF_3):
                if _bound(key):
                    press(key, 1, up_time=0.6)
            self.buff_time = now


class Attack(Command):
    """Faces DIRECTION and uses the main attack ATTACKS times, REPETITIONS times over."""

    def __init__(self, direction, attacks=1, repetitions=1):
        super().__init__(locals())
        self.direction = settings.validate_horizontal_arrows(direction)
        self.attacks = int(attacks)
        self.repetitions = int(repetitions)

    def main(self):
        key_down(self.direction)
        time.sleep(0.05)
        key_up(self.direction)
        if config.stage_fright and utils.bernoulli(0.7):
            time.sleep(utils.rand_float(0.1, 0.3))
        for _ in range(self.repetitions):
            press(Key.ATTACK, self.attacks, up_time=0.25)
        time.sleep(0.2)


class Skill(Command):
    """Presses the key bound to KEY_NAME (e.g. SKILL_2, HP_POTION) PRESSES times."""

    def __init__(self, key_name, presses=1):
        super().__init__(locals())
        self.key_name = str(key_name).upper()
        if not hasattr(Key, self.key_name):
            raise ValueError(f"'{key_name}' is not a key in this command book.")
        self.presses = int(presses)

    def main(self):
        key = getattr(Key, self.key_name)
        if _bound(key):
            press(key, self.presses, up_time=0.25)


class Hop(Command):
    """Jumps in place, or towards DIRECTION if given."""

    def __init__(self, direction='none'):
        super().__init__(locals())
        self.direction = None if str(direction).lower() == 'none' \
            else settings.validate_arrows(direction)

    def main(self):
        if self.direction:
            key_down(self.direction)
            time.sleep(0.05)
        press(Key.JUMP, 1)
        if self.direction:
            key_up(self.direction)
        time.sleep(0.2)
