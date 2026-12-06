"""
Profile-driven command book for MapleStory Classic World.

Skills, keys, buff durations and potions are not hard-coded here. They come from the
skill profile selected in the bot's 'Skills & Potions' tab (resources/profiles/*.json),
so you can change your build without editing code. Works for any class: the default
profile is a level ~20 Magician.

Routine commands:
    Attack(direction, skill='', repetitions=1)
        Face DIRECTION and use an attack skill. With no SKILL, the first enabled attack
        in the profile is used.             e.g.  attack, left, repetitions=3
                                            e.g.  attack, right, skill=Energy Bolt
    Skill(name, presses=0)
        Use any profile skill by name (presses=0 uses the profile's value).
                                            e.g.  skill, Energy Bolt
    Hop(direction='none')     jumps in place or towards a direction (e.g. hop, left)
    Buff runs automatically: each buff is recast just before its duration runs out.
"""

import math
import time
from src.common import config, settings, utils
from src.common import skill_profile
from src.routine.components import Command
from src.common.vkeys import press, key_down, key_up


class Key:
    """Only the jump key lives here; every skill key is set in the Skills & Potions tab."""

    JUMP = 'alt'


def _jump_key():
    return skill_profile.state.ensure().get('jump_key') or Key.JUMP


def use_skill(skill, presses=None):
    """Presses SKILL's key, records when it was used, and waits its cast time."""

    count = presses if presses else skill.get('presses', 1)
    press(skill['key'], count, up_time=0.1)
    skill_profile.state.mark_used(skill)
    time.sleep(max(0.0, float(skill.get('cast_time', 0.6))))


def _move_skill():
    skills = skill_profile.state.skills('move')
    return skills[0] if skills else None


#########################
#       Commands        #
#########################
def step(direction, target):
    """
    One movement step in DIRECTION towards TARGET. Auto Maple's Move command holds the
    arrow key for DIRECTION while this runs.
    """

    if config.stage_fright and direction != 'up' and utils.bernoulli(0.75):
        time.sleep(utils.rand_float(0.1, 0.3))

    move = _move_skill()
    if direction == 'down':
        press(_jump_key(), 1, down_time=0.1)       # Drop through the platform
        time.sleep(0.3)
    elif direction == 'up':
        if move and skill_profile.state.ready(move):
            use_skill(move)
        else:
            press(_jump_key(), 1)                  # Up is held: catch a rope or ladder
            time.sleep(0.6)
    elif move and skill_profile.state.ready(move):
        use_skill(move)
    else:
        press(_jump_key(), 1)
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
        threshold = settings.adjust_tolerance / math.sqrt(2)
        error = utils.distance(config.player_pos, self.target)
        while config.enabled and counter > 0 and error > settings.adjust_tolerance:
            if toggle:
                d_x = self.target[0] - config.player_pos[0]
                if abs(d_x) > threshold:
                    arrow = 'left' if d_x < 0 else 'right'
                    key_down(arrow)
                    walked = 0
                    while config.enabled and walked < 60:
                        remaining = self.target[0] - config.player_pos[0]
                        if abs(remaining) <= threshold or (remaining < 0) != (d_x < 0):
                            break
                        time.sleep(0.05)
                        walked += 1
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
    """Recasts every enabled buff in the profile when its duration is nearly over."""

    def __init__(self):
        super().__init__(locals())

    def main(self):
        for skill in skill_profile.state.skills('buff'):
            if skill_profile.state.ready(skill):
                use_skill(skill)


class Attack(Command):
    """Faces DIRECTION and uses an attack skill (the profile's first attack by default)."""

    def __init__(self, direction, skill='', repetitions=1):
        super().__init__(locals())
        self.direction = settings.validate_horizontal_arrows(direction)
        self.skill_name = str(skill).strip()
        self.repetitions = int(repetitions)

    def _skill(self):
        if self.skill_name:
            skill = skill_profile.state.find(self.skill_name)
            if skill is None:
                print(f"[!] Attack skill '{self.skill_name}' is not an enabled skill in the profile")
            return skill
        attacks = skill_profile.state.skills('attack')
        if not attacks:
            print('[!] No enabled attack skill in the profile (Skills & Potions tab)')
        return attacks[0] if attacks else None

    def main(self):
        skill = self._skill()
        if skill is None:
            return
        key_down(self.direction)        # Tap to face the direction
        time.sleep(0.05)
        key_up(self.direction)
        if config.stage_fright and utils.bernoulli(0.7):
            time.sleep(utils.rand_float(0.1, 0.3))
        for _ in range(self.repetitions):
            if not config.enabled:
                break
            if skill_profile.state.ready(skill):
                use_skill(skill)
            else:
                time.sleep(0.1)


class Skill(Command):
    """Uses the profile skill called NAME."""

    def __init__(self, name, presses=0):
        super().__init__(locals())
        self.skill_name = str(name).strip()
        self.presses = int(presses)

    def main(self):
        skill = skill_profile.state.find(self.skill_name)
        if skill is None:
            print(f"[!] Skill '{self.skill_name}' is not an enabled skill in the profile")
            return
        if skill_profile.state.ready(skill):
            use_skill(skill, self.presses or None)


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
        press(_jump_key(), 1)
        if self.direction:
            key_up(self.direction)
        time.sleep(0.2)
