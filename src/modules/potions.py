"""Drinks HP and MP potions when the bars drop below the thresholds in the skill profile."""

import threading
import time

from src.common import classic, config
from src.common import skill_profile
from src.common.vkeys import press
from src.detection import bars


class Potions:
    def __init__(self):
        config.potions = self
        self.ready = False
        self.hp = None          # Last HP reading (0-1) or None
        self.mp = None
        self.last_drink = {'hp': 0.0, 'mp': 0.0}
        self.thread = threading.Thread(target=self._main)
        self.thread.daemon = True

    def start(self):
        print('\n[~] Started potion monitor')
        self.thread.start()

    def read_bars(self, frame=None):
        """Reads both bars from FRAME (or the latest capture). Returns (hp, mp)."""

        frame = config.capture.frame if frame is None else frame
        potions = skill_profile.state.ensure()['potions']
        self.hp = bars.read_hp(frame, potions['hp']['region'])
        self.mp = bars.read_mp(frame, potions['mp']['region'])
        return self.hp, self.mp

    def _main(self):
        self.ready = True
        while True:
            potions = skill_profile.state.ensure()['potions']
            interval = max(0.1, float(potions.get('check_interval', 0.5)))
            if not (classic.enabled('auto_potions') and potions['enabled']
                    and config.enabled and config.capture is not None):
                time.sleep(interval)
                continue

            hp, mp = self.read_bars()
            now = time.time()
            for bar in self.due(potions, hp, mp, now):
                rule = potions[bar]
                press(rule['key'], 1, down_time=0.05, up_time=0.05)
                self.last_drink[bar] = now
                print(f"[~] {bar.upper()} low, used potion ({rule['key']})")
            time.sleep(interval)

    def due(self, potions, hp, mp, now):
        """Returns the bars ('hp', 'mp') that need a potion right now."""

        result = []
        for bar, value in (('hp', hp), ('mp', mp)):
            rule = potions[bar]
            if value is None or not rule['key']:
                continue
            if value * 100 < float(rule['threshold']) and \
                    now - self.last_drink[bar] >= float(rule['cooldown']):
                result.append(bar)
        return result
