"""
Character skill and potion profiles.

A profile is a JSON file in resources/profiles/ that lists a character's skills (key,
type, buff duration, cooldown) and potion rules (key and HP/MP threshold). The
'Skills & Potions' GUI tab edits these files, the classic_profile command book casts
the skills, and the potion module drinks the potions.

Skill types:
    attack  Used by the routine's Attack command. The first enabled attack is the default.
    buff    Recast automatically every `duration` seconds.
    move    Movement skill such as Teleport, used instead of jumping when enabled.
    other   Only used when a routine calls it by name with the Skill command.
"""

import copy
import json
import os
import time

PROFILE_DIR = os.path.join('resources', 'profiles')
DEFAULT_PROFILE = 'classic_magician'
SKILL_TYPES = ('attack', 'buff', 'move', 'other')

# Bar regions are (x, y, width, height) in pixels relative to the game window's
# top-left corner. [0, 0, 0, 0] means "auto": the bar is found from its HP/MP label.
EMPTY_REGION = [0, 0, 0, 0]

# Seconds before a buff expires at which it is recast
BUFF_REFRESH_MARGIN = 5


def new_skill(name='New skill', key='', type='attack', duration=0, cooldown=0,
              cast_time=0.6, presses=1, enabled=True, notes=''):
    return {
        'name': name, 'key': key, 'type': type,
        'duration': duration,       # Buff length in seconds (buffs only)
        'cooldown': cooldown,       # Seconds before the skill can be used again
        'cast_time': cast_time,     # Seconds to wait after pressing the key
        'presses': presses,         # Key presses per use
        'enabled': enabled,
        'notes': notes,
    }


def default_potions():
    return {
        'enabled': False,           # Off until you have checked the bar readings
        'check_interval': 0.5,      # Seconds between bar readings
        'hp': {'key': '', 'threshold': 50, 'cooldown': 1.0,
               'region': list(EMPTY_REGION)},
        'mp': {'key': '', 'threshold': 30, 'cooldown': 1.0,
               'region': list(EMPTY_REGION)},
    }


# Defaults for a Classic World Magician around level 20 (1st job, 2nd job at 30).
# Durations marked "verify" are placeholders: check the in-game skill tooltip.
CLASSIC_MAGICIAN = {
    'name': 'Classic Magician (1st job)',
    'jump_key': 'alt',
    # Keys match the quickslots in the level 17 Magician screenshot: Magic Claw on
    # Shift, Energy Bolt on Ctrl, red HP potions on Insert. The buffs were not on the
    # quickslots, so they are disabled until their keys are set.
    'skills': [
        new_skill('Magic Claw', 'shift', 'attack', cast_time=0.7,
                  notes='Two hits, reaches through platforms'),
        new_skill('Energy Bolt', 'ctrl', 'attack', cast_time=0.7,
                  notes='One strong hit, longer range than Magic Claw'),
        new_skill('Magic Guard', 'f1', 'buff', duration=300, cast_time=0.8, enabled=False,
                  notes='Moves damage to MP. Set your key and check the duration in game'),
        new_skill('Magic Armor', 'f2', 'buff', duration=600, cast_time=0.8, enabled=False,
                  notes='+WDEF/MDEF; 600 s at max level. Set your key, then enable'),
        new_skill('Teleport', 'v', 'move', cast_time=0.3, enabled=False,
                  notes='2nd job (level 30). Enable once learned'),
    ],
    'potions': dict(default_potions(), hp={'key': 'insert', 'threshold': 50, 'cooldown': 1.0,
                                           'region': list(EMPTY_REGION)}),
}


def profile_path(name):
    return os.path.join(PROFILE_DIR, f'{name}.json')


def list_profiles():
    if not os.path.isdir(PROFILE_DIR):
        return []
    return sorted(os.path.splitext(f)[0] for f in os.listdir(PROFILE_DIR) if f.endswith('.json'))


def normalize(data):
    """Fills in any missing fields so older or hand-edited profiles still load."""

    profile = {'name': data.get('name', 'Unnamed profile'),
               'jump_key': data.get('jump_key', 'alt'),
               'skills': [],
               'potions': default_potions()}
    for skill in data.get('skills', []):
        full = new_skill()
        full.update({k: v for k, v in skill.items() if k in full})
        if full['type'] not in SKILL_TYPES:
            full['type'] = 'other'
        profile['skills'].append(full)
    potions = data.get('potions', {})
    for k in ('enabled', 'check_interval'):
        if k in potions:
            profile['potions'][k] = potions[k]
    for bar in ('hp', 'mp'):
        profile['potions'][bar].update(potions.get(bar, {}))
    return profile


def load(name=DEFAULT_PROFILE):
    """Loads profile NAME, creating the default Magician profile if none exists yet."""

    path = profile_path(name)
    if not os.path.isfile(path):
        data = copy.deepcopy(CLASSIC_MAGICIAN) if name == DEFAULT_PROFILE else {'name': name}
        profile = normalize(data)
        save(name, profile)
        return profile
    with open(path, 'r', encoding='utf-8') as f:
        return normalize(json.load(f))


def save(name, profile):
    os.makedirs(PROFILE_DIR, exist_ok=True)
    with open(profile_path(name), 'w', encoding='utf-8') as f:
        json.dump(normalize(profile), f, indent=2)


#################################
#     Active profile + timers   #
#################################
class SkillState:
    """Holds the active profile and when each skill was last used."""

    def __init__(self):
        self.name = None
        self.profile = None
        self.last_used = {}

    def activate(self, name):
        self.name = name
        self.profile = load(name)
        self.last_used = {}
        print(f"[~] Loaded skill profile '{name}'")

    def ensure(self):
        if self.profile is None:
            self.activate(DEFAULT_PROFILE)
        return self.profile

    def reload(self):
        """Re-reads the active profile from disk, keeping skill timers."""

        timers = self.last_used
        self.activate(self.name or DEFAULT_PROFILE)
        self.last_used = timers

    def skills(self, type=None, enabled_only=True):
        result = []
        for skill in self.ensure()['skills']:
            if enabled_only and (not skill['enabled'] or not skill['key']):
                continue
            if type is None or skill['type'] == type:
                result.append(skill)
        return result

    def find(self, name):
        name = str(name).strip().lower()
        for skill in self.skills():
            if skill['name'].lower() == name:
                return skill
        return None

    def ready(self, skill, now=None):
        """True if SKILL is off cooldown (and, for buffs, its duration has run out)."""

        now = time.time() if now is None else now
        last = self.last_used.get(skill['name'])
        if last is None:
            return True
        wait = skill['cooldown']
        if skill['type'] == 'buff':
            # Recast a few seconds before the buff runs out
            wait = max(wait, skill['duration'] - BUFF_REFRESH_MARGIN)
        return now - last >= wait

    def mark_used(self, skill, now=None):
        self.last_used[skill['name']] = time.time() if now is None else now


state = SkillState()
