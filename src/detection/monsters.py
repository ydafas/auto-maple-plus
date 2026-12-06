"""
Finds your character and nearby monsters on the game screen.

Character: located from your name tag (white text under the character), matched as a
black-and-white template so the tag's see-through background doesn't matter. Capture
your own tag from the Maps & Explore tab if your character name changes.

Monsters: found by motion. Two screenshots are taken a fraction of a second apart while
the character stands still (so the camera doesn't move). Monsters are always animating,
so the pixels that changed between the two shots, away from the character and the UI,
are treated as monsters. Other players and some animated scenery can also show up;
attacking them does no harm.
"""

import cv2
import numpy as np

from src.common import templates

NAME_TAG_TEMPLATE = 'name_tag.png'
WHITE_LEVEL = 200               # Name-tag text pixels are brighter than this in every channel
NAME_TAG_THRESHOLD = 0.75
HUD_HEIGHT = 160                # Bottom of the window covered by chat, quickslots and status bar

# Motion detection
DIFF_THRESHOLD = 28             # Gray-level change that counts as motion
MIN_BLOB_AREA = 60              # Pixels; smaller changes are noise or damage numbers
MAX_BLOB_AREA = 12000           # Pixels; bigger changes are skill effects or scenery
CAMERA_MOVED_RATIO = 0.05       # If more than this share of the screen changed, the camera moved
PLAYER_BOX = (45, 100, 15)      # Ignore motion this close to the character: (half width, above, below)
MIN_TARGET_DX = 35              # Ignore blobs closer than this horizontally (pets, own effects)


def white_mask(image):
    return ((image[:, :, :3].min(axis=2) > WHITE_LEVEL) * 255).astype(np.uint8)


def locate_player(frame, template=None):
    """
    Finds your character on screen from its name tag.
    :return:    (x, y) of the character's feet in FRAME pixels, or None.
    """

    template = templates.load(NAME_TAG_TEMPLATE) if template is None else template
    if frame is None or template is None:
        return None
    searchable = frame[:max(1, frame.shape[0] - HUD_HEIGHT)]   # The HUD shows the name too
    mask = white_mask(searchable)
    if mask.shape[0] < template.shape[0] or mask.shape[1] < template.shape[1]:
        return None
    result = cv2.matchTemplate(mask, template, cv2.TM_CCOEFF_NORMED)
    _, score, _, (x, y) = cv2.minMaxLoc(result)
    if score < NAME_TAG_THRESHOLD:
        return None
    return x + template.shape[1] // 2, y - 3


def make_name_tag_template(crop):
    """Turns a screenshot crop around your name tag into a tight black-and-white template."""

    mask = white_mask(crop)
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None
    return mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def find_motion(frame_a, frame_b, player=None, ignore=(), min_area=MIN_BLOB_AREA,
                max_area=MAX_BLOB_AREA, debug=None):
    """
    Finds moving things between two screenshots taken a moment apart.
    :param player:  (x, y) of the character's feet; motion around it is ignored.
    :param ignore:  Extra (x, y, w, h) rectangles to ignore, e.g. the minimap window.
    :param debug:   Optional dict; filled with the motion mask, the changed share of the
                    screen and every blob found (before the size filter).
    :return:        A list of (x, y, area) blobs, where (x, y) is the blob's bottom-centre,
                    or None if the camera moved between the shots.
    """

    if frame_a is None or frame_b is None or frame_a.shape != frame_b.shape:
        return None
    gray_a = cv2.cvtColor(np.ascontiguousarray(frame_a[:, :, :3]), cv2.COLOR_BGR2GRAY)
    gray_b = cv2.cvtColor(np.ascontiguousarray(frame_b[:, :, :3]), cv2.COLOR_BGR2GRAY)
    changed = (cv2.absdiff(gray_a, gray_b) > DIFF_THRESHOLD).astype(np.uint8) * 255

    height, width = changed.shape
    changed[max(0, height - HUD_HEIGHT):] = 0
    for x, y, w, h in ignore:
        changed[max(0, y):y + h, max(0, x):x + w] = 0
    if player is not None:
        px, py = player
        half, above, below = PLAYER_BOX
        changed[max(0, py - above):py + below, max(0, px - half):px + half] = 0

    ratio = np.count_nonzero(changed) / changed.size
    if debug is not None:
        debug['ratio'] = ratio
        debug['mask'] = changed
        debug['boxes'] = []
    if ratio > CAMERA_MOVED_RATIO:
        return None

    changed = cv2.morphologyEx(changed, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(changed)
    blobs = []
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        if debug is not None:
            debug['boxes'].append((int(x), int(y), int(w), int(h), int(area)))
        if min_area <= area <= max_area:
            blobs.append((int(x + w // 2), int(y + h), int(area)))
    return blobs


def targets_in_range(blobs, player, h_range, v_range):
    """
    Picks the blobs a horizontal attack could reach.
    :param h_range:     Max horizontal distance in pixels.
    :param v_range:     Max vertical distance from the character's feet in pixels.
    :return:            Blobs sorted nearest first, each as (dx, dy, area).
    """

    if not blobs or player is None:
        return []
    px, py = player
    hits = []
    for x, y, area in blobs:
        dx, dy = x - px, y - py
        if MIN_TARGET_DX <= abs(dx) <= h_range and abs(dy) <= v_range:
            hits.append((dx, dy, area))
    hits.sort(key=lambda h: abs(h[0]))
    return hits


class SpotMemory:
    """
    Remembers where the bot keeps attacking. Something that still moves after many
    attacks in the same spot isn't a monster it can kill (spinning mesos, animated
    scenery, a monster out of reach), so that spot is ignored for a while.
    Positions are screen pixels, so call clear() whenever the camera moves.
    """

    def __init__(self, cell=48, max_rounds=4, ignore_for=15.0):
        self.cell = cell
        self.max_rounds = max_rounds
        self.ignore_for = ignore_for
        self.rounds = {}
        self.ignored = {}

    def _key(self, pos):
        return int(pos[0]) // self.cell, int(pos[1]) // self.cell

    def _near(self, table, pos):
        kx, ky = self._key(pos)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if (kx + dx, ky + dy) in table:
                    return kx + dx, ky + dy
        return None

    def is_ignored(self, pos, now):
        key = self._near(self.ignored, pos)
        if key is None:
            return False
        if now >= self.ignored[key]:
            del self.ignored[key]
            return False
        return True

    def attacked(self, pos, now):
        """Counts a round of attacks at POS. Returns True if POS is now ignored."""

        key = self._near(self.rounds, pos) or self._key(pos)
        self.rounds[key] = self.rounds.get(key, 0) + 1
        if self.rounds[key] >= self.max_rounds:
            del self.rounds[key]
            self.ignored[key] = now + self.ignore_for
            return True
        return False

    def clear(self):
        self.rounds.clear()
        self.ignored.clear()
