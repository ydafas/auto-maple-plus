"""A module for detecting in-game events and raising flags the notifier and bot act on."""

import time
import threading
from datetime import datetime

import cv2
import mss
import mss.tools
import numpy as np

from src.common import classic, config, templates, utils
from src.gui.automation.main import AutomationParams
from src.modules import watcher_scan_table
from src.routine.components import Point
import src.modules.automation as automation

# A rune's symbol on the minimap
RUNE_RANGES = (
    ((141, 148, 245), (146, 158, 255)),
)

# Other players' symbols on the minimap
OTHER_RANGES = (
    ((0, 245, 215), (10, 255, 255)),
)

# Seconds the player position must stay the same before raising player_stuck
STATIONARY_SECONDS = 15


def _color_template(name, ranges):
    """Loads a colour template and keeps only the pixels inside RANGES (grayscale result)."""

    image = templates.load(name, flags=cv2.IMREAD_COLOR)
    if image is None:
        return None
    return cv2.cvtColor(utils.filter_color(image, ranges), cv2.COLOR_BGR2GRAY)


class Watcher:
    def __init__(self):
        self.ready = False
        self.thread = threading.Thread(target=self._main)
        self.thread.daemon = True

        self.rune_alert_delay = 270         # 4.5 minutes

        self.rune_template = None
        self.other_template = None
        self.rune_cd_templates = []
        self.login_template = None
        self.second_pw_template = None

        # Scans that apply to the active profile, grouped by the config flag they raise
        self.scans_by_flag = {}
        self.first_seen = {}

    def start(self):
        """Starts this Watcher's thread."""

        print('\n[~] Started watcher')
        self._load_templates()
        self.thread.start()

    def _load_templates(self):
        if classic.enabled('runes'):
            self.rune_template = _color_template('rune_template.png', RUNE_RANGES)
        if classic.enabled('rune_cooldown'):
            self.rune_cd_templates = [t for t in (templates.load('runeCD.png'),
                                                  templates.load('runeCD2.png')) if t is not None]
        if classic.enabled('other_player_detection'):
            self.other_template = _color_template('other_template.png', OTHER_RANGES)
        if classic.enabled('auto_login'):
            self.login_template = templates.load('Login.png')
        if classic.enabled('second_password_keypad'):
            self.second_pw_template = templates.load('2ndpwKB.png')

        for name, scan in watcher_scan_table.SCANS.items():
            if not classic.enabled(scan['feature']):
                continue
            image = templates.load(scan['image'])
            if image is None:
                print(f" !  Watcher scan '{name}' skipped: template '{scan['image']}' not found")
                continue
            entry = dict(scan, name=name, template=image)
            self.scans_by_flag.setdefault(scan['flag'], []).append(entry)

    def _main(self):
        self.ready = True
        rune_start_time = time.time()
        last_pos = None
        last_pos_time = datetime.now()

        while True:
            frame = config.capture.frame
            minimap = config.capture.minimap.get('minimap') if config.capture.minimap else None
            if frame is None or minimap is None:
                time.sleep(0.1)
                continue

            if config.enabled:
                rune_start_time = self._check_runes(frame, minimap, rune_start_time)
                self._check_other_players(minimap)
                self._run_scans(frame)
                if classic.enabled('chat_detection'):
                    self._check_chat()
                if classic.enabled('stationary_detection'):
                    if last_pos != config.player_pos:
                        last_pos = config.player_pos
                        last_pos_time = datetime.now()
                        config.player_stuck = False
                    elif (datetime.now() - last_pos_time).total_seconds() > STATIONARY_SECONDS:
                        config.player_stuck = True

            try:
                config.gui.runtime_console.runtimeFlags.update_All_Flags()
            except Exception:
                pass

            # The login screens are checked whether or not the bot is running
            if self.login_template is not None and utils.multi_match(frame, self.login_template, 0.7):
                if AutomationParams('Automation Settings').get('auto_login2FA_toggle'):
                    automation.autoLogin()
            if self.second_pw_template is not None and utils.multi_match(frame, self.second_pw_template, 0.8):
                if AutomationParams('Automation Settings').get('auto_2ndPW_toggle'):
                    automation.auto2ndPW()

            time.sleep(0.1)

    def _check_runes(self, frame, minimap, rune_start_time):
        """Finds runes on the minimap and tells the bot where the closest routine Point is."""

        if self.rune_cd_templates:
            config.rune_cd = any(utils.multi_match(frame, t, threshold=0.85)
                                 for t in self.rune_cd_templates)
            config.gui.view.monitoringconsole.set_runecdstat(
                'Cooling down...' if config.rune_cd else 'Ready to Solve')
        elif not classic.enabled('runes'):
            config.gui.view.monitoringconsole.set_runecdstat('Disabled')

        if self.rune_template is None:
            return rune_start_time

        now = time.time()
        if not config.bot.rune_active:
            filtered = utils.filter_color(minimap, RUNE_RANGES)
            matches = utils.multi_match(filtered, self.rune_template, threshold=0.9)
            if matches and config.routine.sequence:
                config.bot.rune_pos = utils.convert_to_relative(matches[0], minimap)
                distances = list(map(distance_to_rune, config.routine.sequence))
                index = np.argmin(distances)
                config.bot.rune_closest_pos = config.routine[index].location
                if not config.rune_cd:
                    config.bot.rune_active = True
            return now
        if now - rune_start_time > self.rune_alert_delay:      # Give up on an unsolved rune
            config.bot.rune_active = False
        return rune_start_time

    def _check_other_players(self, minimap):
        if self.other_template is None:
            return
        filtered = utils.filter_color(minimap, OTHER_RANGES)
        others = len(utils.multi_match(filtered, self.other_template, threshold=0.5))
        config.map_overcrowded = others > 1
        config.stage_fright = others > 0
        config.gui.view.monitoringconsole.set_noOthers(str(others))

    def _run_scans(self, frame):
        """Runs the scan table. A flag is raised if any scan that maps to it holds long enough."""

        now = datetime.now()
        for flag, scans in self.scans_by_flag.items():
            raised = False
            for scan in scans:
                visible = bool(utils.multi_match(frame, scan['template'], threshold=scan['match']))
                condition = (not visible) if scan['invert'] else visible
                if condition:
                    first = self.first_seen.setdefault(scan['name'], now)
                    if (now - first).total_seconds() >= scan['threshold']:
                        raised = True
                else:
                    self.first_seen.pop(scan['name'], None)
            setattr(config, flag, raised)

    @staticmethod
    def _check_chat():
        """Raises chatbox_msg when white (GM / whisper / other user) text appears in chat."""

        try:
            window = config.capture.window
            box = {
                'top': window['top'] + window['height'] - 125,
                'left': window['left'] + 15,
                'width': 390,
                'height': 100,
            }
            with mss.mss() as sct:
                shot = sct.grab(box)
            img = cv2.cvtColor(np.array(shot), cv2.COLOR_BGRA2BGR)
            # Keep a copy so the notifier can attach it to the Discord alert
            cv2.imwrite('assets/chat.png', img)

            # Ignore the light-yellow achievement megaphone colour
            no_achievement = cv2.bitwise_and(
                img, img, mask=cv2.bitwise_not(cv2.inRange(img, (255, 255, 220), (255, 255, 230))))
            white = cv2.inRange(no_achievement, (210, 210, 210), (255, 255, 255))
            config.chatbox_msg = np.count_nonzero(white) >= 80
        except Exception as e:
            print(f' !  Chat scan failed: {e}')


#################################
#       Helper Functions        #
#################################
def distance_to_rune(point):
    """
    Calculates the distance from POINT to the rune.
    :param point:   The position to check.
    :return:        The distance from POINT to the rune, infinity if it is not a Point object.
    """

    if isinstance(point, Point):
        return utils.distance(config.bot.rune_pos, point.location)
    return float('inf')
