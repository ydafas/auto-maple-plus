"""
Explore mode: recognize the current map, walk its learned platforms and attack monsters.

How it works:
  1. Learning (F8, or the Maps & Explore tab): you walk around the map while the bot
     records where you stand and how you move between platforms. Saved per map.
  2. Exploring (F4 with Explore mode on): the bot recognizes the map from the minimap,
     loads what it learned, then repeats: scan for monsters, attack the nearest one in
     range, otherwise walk along the platform. After a while on one platform it moves
     to the next one using the jumps, drops and ropes it saw you use.

Unknown map: the bot stays where it is and attacks monsters that come into range.
"""

import os
import threading
import time

import cv2

from src.common import classic, config, map_db, skill_profile
from src.common.interfaces import Configurable
from src.common.map_learner import MapLearner, apply_to
from src.common.vkeys import key_down, key_up, press
from src.detection import monsters

ARRIVE_TOLERANCE = 0.008        # How close (relative x) counts as "arrived" when walking


MIN_PATROL_WIDTH = 0.03            # Platforms narrower than this (relative x) aren't patrolled


class ExploreSettings(Configurable):
    DEFAULT_CONFIG = {
        'enabled': False,           # F4 explores instead of running the loaded routine
        'h_range': 320,             # Attack reach in screen pixels
        'v_range': 70,              # Max height difference of a target in screen pixels
        'scan_delay': 0.15,         # Seconds between the two screenshots of a scan
        'walk_time': 0.4,           # Seconds per patrol step
        'platform_time': 40,        # Seconds on one platform before moving to the next
        'attacks_per_target': 3,
        'max_rounds_per_spot': 4,   # Rounds of attacks on one spot before ignoring it
        'min_area': monsters.MIN_BLOB_AREA,
        'max_area': monsters.MAX_BLOB_AREA,
        'edge_margin': 0.02,        # Stay this far (relative x) from platform edges
    }


class Explorer:
    def __init__(self):
        config.explorer = self
        self.settings = ExploreSettings('explore')
        self.learner = MapLearner()
        self.learning = False
        self.record = None
        self.status = 'Idle'

        self.patrol_dir = 'right'
        self.platform_id = None
        self.platform_since = 0.0
        self.visit_order = []
        self.last_identify = 0.0
        self.spots = monsters.SpotMemory()
        self.last_player = (0, 0)
        self.last_targets = []

        self.ready = False
        self.thread = threading.Thread(target=self._learn_loop)
        self.thread.daemon = True

    def start(self):
        print('\n[~] Started map explorer')
        self.thread.start()

    def on_start(self):
        """Forgets the current map so it is recognized again (shortly after recalibration)."""

        self.record = None
        self.platform_id = None
        self.visit_order = []
        self.last_identify = time.time() - 4
        self.spots.clear()

    def active(self):
        return bool(self.settings.get('enabled')) and classic.enabled('auto_explore')

    #################################
    #       Map recognition         #
    #################################
    def _minimap(self):
        if config.capture is None or not config.capture.minimap:
            return None
        return config.capture.minimap.get('minimap')

    def _header(self):
        if config.capture is None or not config.capture.minimap:
            return None
        return config.capture.minimap.get('header')

    def identify(self, verbose=False):
        """Recognizes the current map. Returns its record or None."""

        minimap, header = self._minimap(), self._header()
        self.last_identify = time.time()
        if minimap is None:
            self.status = 'No minimap yet'
            return None
        minimap = minimap.copy()
        header = None if header is None else header.copy()
        report = []
        record, score = map_db.identify(minimap, header=header, report=report)
        if record is not None:
            if self.record is None or self.record['id'] != record['id']:
                print(f"[~] Recognized map '{record['name']}' ({score:.2f})")
                self.visit_order = []
            self.record = record
            self.status = f"Map: {record['name']}"
        else:
            if self.record is not None or verbose or self.status != 'Unknown map (press F8 to learn it)':
                self._report_unknown(minimap, header, report)
            self.record = None
            self.status = 'Unknown map (press F8 to learn it)'
        return self.record

    @staticmethod
    def _report_unknown(minimap, header, report):
        """Prints how close each saved map came and saves what the bot saw, for checking."""

        folder = os.path.join('debug', 'map')
        try:
            os.makedirs(folder, exist_ok=True)
            cv2.imwrite(os.path.join(folder, 'live_minimap.png'), minimap)
            if header is not None:
                cv2.imwrite(os.path.join(folder, 'live_header.png'), header)
        except (OSError, cv2.error):
            pass
        scores = ', '.join(f'{name}: {score:.2f} by {method} (needs {threshold:.2f})'
                           for name, score, threshold, method in report) or 'no saved maps'
        print(f'[~] Map not recognized. {scores}')
        try:
            with open(os.path.join(folder, 'scores.txt'), 'w') as f:
                f.write(f'minimap size={minimap.shape} header='
                        f'{None if header is None else header.shape}\n{scores}\n')
        except OSError:
            pass

    #################################
    #           Learning            #
    #################################
    def toggle_learning(self):
        if self.learning:
            self.stop_learning()
        else:
            self.start_learning()

    def start_learning(self):
        minimap = self._minimap()
        if minimap is None:
            print('[!] Cannot learn: no minimap captured yet')
            return False
        header = self._header()
        self.learn_images = (minimap.copy(), None if header is None else header.copy())
        record, _ = map_db.identify(minimap, header=header)
        self.record = record or map_db.new_record(minimap)
        self.learner.reset()
        self.learning = True
        self.status = f"Learning '{self.record['name']}': walk the platforms, use the ropes"
        print(f"\n[~] Learning map '{self.record['name']}'. Walk around, then press F8 again")
        return True

    def stop_learning(self, save=True):
        self.learning = False
        if not save or self.record is None:
            self.status = 'Learning cancelled'
            return
        platforms, links = apply_to(self.learner, self.record)
        minimap, header = getattr(self, 'learn_images', (None, None))
        map_db.save(self.record, minimap, header)
        self.visit_order = []
        self.status = f"Saved '{self.record['name']}': {platforms} platforms, {links} moves"
        print(f'[~] {self.status}')

    def _learn_loop(self):
        self.ready = True
        while True:
            if self.learning:
                self.learner.feed(config.player_pos)
            time.sleep(0.1)

    #################################
    #         Explore loop          #
    #################################
    def step(self):
        """Runs one explore cycle. Called repeatedly by the bot while it is enabled."""

        if self.record is None and time.time() - self.last_identify > 5:
            self.identify()
        self._cast_buffs()

        targets = self.scan()
        if targets:
            dx, dy, _ = targets[0]
            self.attack(dx)
            px, py = self.last_player
            self.spots.max_rounds = max(1, int(self.settings.get('max_rounds_per_spot')))
            if self.spots.attacked((px + dx, py + dy), time.time()):
                print(f'[~] Still moving after {self.spots.max_rounds} rounds of attacks; '
                      'ignoring that spot for a while')
            return
        self.spots.rounds.clear()       # Nothing left to hit: start counting afresh

        if self.record is None or not self.record['platforms']:
            self.say('Map not recognized - standing still and attacking what comes close. '
                     'Press F5, or learn this map with F8.')
            time.sleep(0.2)
            return

        platform = map_db.platform_at(self.record, config.player_pos)
        if platform is None:
            self.off_platform = getattr(self, 'off_platform', 0) + 1
            if self.off_platform > 20:  # ~3 s: not just a jump or a fall
                pos = tuple(round(v, 3) for v in config.player_pos)
                self.say(f"Not on a learned platform of '{self.record['name']}' at {pos} - "
                         'learn this spot with F8.')
            time.sleep(0.15)
            return
        self.off_platform = 0
        self.say(f"Patrolling platform {platform['id']} of '{self.record['name']}'")

        now = time.time()
        if platform['id'] != self.platform_id:
            self.platform_id = platform['id']
            self.platform_since = now
        if now - self.platform_since > float(self.settings.get('platform_time')):
            if self.go_to_next_platform(platform):
                return
            self.platform_since = now
        self.patrol(platform)

    def say(self, message):
        """Sets the status shown in the GUI and prints it once when it changes."""

        if message != self.status:
            print(f'[~] Explore: {message}')
        self.status = message

    def scan(self, details=None):
        """
        Takes two screenshots a moment apart and returns monsters in attack range.
        :param details:     Optional dict; filled with the frames, the character position
                            and the raw motion data, for the Test monster scan button.
        """

        if config.capture is None or config.capture.frame is None:
            return []
        blobs, player, found = None, None, None
        debug = {} if details is not None else None
        for attempt in range(3):        # The camera keeps easing for a moment after moving
            first = config.capture.frame.copy()
            time.sleep(float(self.settings.get('scan_delay')))
            second = config.capture.frame.copy()
            found = player = monsters.locate_player(second)
            if player is None:
                height, width = second.shape[:2]
                player = (width // 2, int(height * 0.62))   # The camera roughly centres the character
            blobs = monsters.find_motion(first, second, player, ignore=self._ignore_regions(),
                                         min_area=int(self.settings.get('min_area')),
                                         max_area=int(self.settings.get('max_area')),
                                         debug=debug)
            if blobs is not None:
                break
        targets = monsters.targets_in_range(blobs, player,
                                            float(self.settings.get('h_range')),
                                            float(self.settings.get('v_range')))
        now = time.time()
        targets = [t for t in targets
                   if not self.spots.is_ignored((player[0] + t[0], player[1] + t[1]), now)]
        self.last_player = player
        if details is not None:
            details.update(debug or {})
            details.update(first=first, second=second, player=player, found=found,
                           blobs=blobs, targets=targets, attempts=attempt + 1,
                           same_frame=bool((first == second).all()))
        return targets

    def _ignore_regions(self):
        """The minimap window shows moving dots, so it is excluded from motion detection."""

        mm = getattr(config.capture, 'mm_tl', None), getattr(config.capture, 'mm_br', None)
        if mm[0] is None or mm[1] is None:
            return [(0, 0, 260, 260)]
        (x1, y1), (x2, y2) = mm
        return [(0, 0, x2 + 20, y2 + 25)]

    def attack(self, dx):
        attacks = skill_profile.state.skills('attack')
        if not attacks:
            self.status = 'No enabled attack skill in Skills & Potions'
            time.sleep(0.5)
            return
        skill = attacks[0]
        direction = 'left' if dx < 0 else 'right'
        key_down(direction)                 # Tap to face the monster
        time.sleep(0.05)
        key_up(direction)
        for _ in range(int(self.settings.get('attacks_per_target'))):
            if not config.enabled:
                return
            if skill_profile.state.ready(skill):
                press(skill['key'], skill.get('presses', 1), up_time=0.1)
                skill_profile.state.mark_used(skill)
                time.sleep(max(0.0, float(skill.get('cast_time', 0.6))))
            else:
                time.sleep(0.1)

    def _cast_buffs(self):
        for skill in skill_profile.state.skills('buff'):
            if config.enabled and skill_profile.state.ready(skill):
                press(skill['key'], skill.get('presses', 1), up_time=0.1)
                skill_profile.state.mark_used(skill)
                time.sleep(max(0.0, float(skill.get('cast_time', 0.6))))

    #################################
    #           Movement            #
    #################################
    def _jump_key(self):
        return skill_profile.state.ensure().get('jump_key') or 'alt'

    def patrol(self, platform):
        """Walks one step along PLATFORM, turning around near its edges."""

        margin = float(self.settings.get('edge_margin'))
        left, right = platform['x_min'] + margin, platform['x_max'] - margin
        x = config.player_pos[0]
        if right - left < MIN_PATROL_WIDTH:
            if self.leave_sliver(platform):
                return
            time.sleep(0.2)             # A real ledge with no way off: stand and fight
            return
        if x >= right:
            self.patrol_dir = 'left'
        elif x <= left:
            self.patrol_dir = 'right'
        limit = left if self.patrol_dir == 'left' else right
        self.walk_to(limit, max_time=float(self.settings.get('walk_time')))

    def leave_sliver(self, platform):
        """
        Moves off a platform too narrow to patrol (often just the uneven end of a floor)
        onto the nearest wider one. Returns True if it moved.
        """

        wider = [p for p in self.record['platforms']
                 if p['id'] != platform['id'] and p['x_max'] - p['x_min'] >= 2 * MIN_PATROL_WIDTH]
        if not wider:
            return False
        for link in self.record['links']:
            if link['from'] == platform['id'] and any(p['id'] == link['to'] for p in wider):
                self.say(f"Leaving narrow platform {platform['id']} for platform {link['to']}")
                self.follow(link)
                return True
        x, y = config.player_pos
        level = [p for p in wider if abs(p['y'] - y) <= 0.03]
        if not level:
            return False
        nearest = min(level, key=lambda p: min(abs(p['x_min'] - x), abs(p['x_max'] - x)))
        target = nearest['x_min'] + 0.02 if nearest['x_min'] > x else nearest['x_max'] - 0.02
        self.say(f"Leaving narrow platform {platform['id']} for platform {nearest['id']}")
        self.walk_to(target)
        return True

    def walk_to(self, target_x, max_time=4.0):
        """Walks towards TARGET_X until close, past it, stuck, or out of time."""

        start = time.time()
        x = config.player_pos[0]
        if abs(target_x - x) <= ARRIVE_TOLERANCE:
            return True
        direction = 'left' if target_x < x else 'right'
        key_down(direction)
        last_x, last_move = x, start
        try:
            while config.enabled and time.time() - start < max_time:
                x = config.player_pos[0]
                remaining = target_x - x
                if abs(remaining) <= ARRIVE_TOLERANCE or (remaining < 0) != (direction == 'left'):
                    return True
                if abs(x - last_x) > 0.002:
                    last_x, last_move = x, time.time()
                elif time.time() - last_move > 0.8:
                    return False        # Stuck against something
                time.sleep(0.03)
        finally:
            key_up(direction)
        return False

    def go_to_next_platform(self, platform):
        """Travels to the next platform in the visit order. Returns True if it moved."""

        reachable = sorted(map_db.reachable(self.record, platform['id']) - {platform['id']})
        if not reachable:
            return False
        if not self.visit_order or self.visit_order[0] not in reachable:
            self.visit_order = reachable
        goal = self.visit_order.pop(0)
        self.visit_order.append(goal)
        path = map_db.find_path(self.record, platform['id'], goal)
        if not path:
            return False
        goal_p = map_db.platform_by_id(self.record, goal)
        self.status = f"Moving to platform {goal} ({len(path)} moves)"
        for link in path:
            if not config.enabled:
                return True
            self.follow(link)
            here = map_db.platform_at(self.record, config.player_pos)
            if here is None or here['id'] != link['to']:
                break                   # Missed: replan from wherever we landed next cycle
        landed = map_db.platform_at(self.record, config.player_pos)
        if landed is not None and goal_p is not None and landed['id'] == goal_p['id']:
            self.status = f"On platform {goal}"
        return True

    def follow(self, link):
        """Repeats one learned move between platforms."""
        self.spots.clear()                  # The camera moves to a new platform

        self.walk_to(link['depart_x'])
        target = map_db.platform_by_id(self.record, link['to'])
        kind = link['kind']
        jump = self._jump_key()
        toward = 'left' if link['arrive_x'] < link['depart_x'] else 'right'

        if kind == 'down':
            key_down('down')
            time.sleep(0.05)
            press(jump, 1, down_time=0.1)
            key_up('down')
        elif kind == 'rope':
            key_down('up')
            press(jump, 1)
            deadline = time.time() + 8
            last_y, last_change = config.player_pos[1], time.time()
            while config.enabled and time.time() < deadline:
                y = config.player_pos[1]
                if target is not None and y <= target['y'] + 0.004:
                    break
                if abs(y - last_y) > 0.002:
                    last_y, last_change = y, time.time()
                elif time.time() - last_change > 1.0:
                    break               # Not climbing any more
                time.sleep(0.05)
            key_up('up')
        elif kind == 'up':
            moves = skill_profile.state.skills('move')
            key_down('up')
            if moves and skill_profile.state.ready(moves[0]):
                press(moves[0]['key'], 1)
                skill_profile.state.mark_used(moves[0])
            else:
                press(jump, 1)
                time.sleep(0.4)
            key_up('up')
        else:                           # across
            key_down(toward)
            press(jump, 1)
            time.sleep(0.45)
            key_up(toward)
        self._wait_to_land()

    def _wait_to_land(self, timeout=3.0):
        start = time.time()
        last_y, steady_since = config.player_pos[1], time.time()
        while config.enabled and time.time() - start < timeout:
            y = config.player_pos[1]
            if abs(y - last_y) > 0.002:
                last_y, steady_since = y, time.time()
            elif time.time() - steady_since > 0.3:
                return
            time.sleep(0.03)
