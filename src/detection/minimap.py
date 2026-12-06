"""
Pure image functions for finding the minimap and the player's dot.

These have no Windows dependencies, so they can be tested offline against saved
screenshots (see tests/test_screenshots.py and tools/detect_screenshot.py).
"""

from src.common import templates, utils

# Where the minimap's map area sits relative to the corner templates, in pixels.
# Classic World's minimap has a header (title and map name) above the map, so the
# corner templates are cut from the frame band just above the map (top-left) and the
# frame just below it (bottom-right).
#   TL_OFFSET: from the top-left of the top-left template match to the map's top-left
#   BR_OFFSET: from the bottom-right of the bottom-right match to the map's bottom-right
# If tools/detect_screenshot.py draws the yellow box shifted, adjust these.
TL_OFFSET = (5, 13)
BR_OFFSET = (-5, -13)

PLAYER_MATCH_THRESHOLD = 0.8

# The minimap window's header shows the map's icon and name ("Victoria Road" / "The
# Forest South of Ellinia") in the band from HEADER_TOP to HEADER_BOTTOM pixels above
# the map area. The name never changes, so it is the most reliable way to tell maps apart.
HEADER_TOP = 46
HEADER_BOTTOM = 14


def corner_templates():
    """Returns the (top-left, bottom-right) minimap corner templates."""

    return (templates.load('minimap_tl_template.png', required=True),
            templates.load('minimap_br_template.png', required=True))


def player_template():
    return templates.load('player_template.png', required=True)


def find_minimap(frame):
    """
    Locates the minimap inside a full game screenshot.
    :param frame:   A BGR, BGRA or grayscale screenshot of the game window.
    :return:        (top_left, bottom_right) pixel corners of the minimap's inner area.
    """

    tl_template, br_template = corner_templates()
    pt_height, pt_width = player_template().shape
    tl, _ = utils.single_match(frame, tl_template)
    _, br = utils.single_match(frame, br_template)
    mm_tl = (tl[0] + TL_OFFSET[0], tl[1] + TL_OFFSET[1])
    mm_br = (
        max(mm_tl[0] + pt_width, br[0] + BR_OFFSET[0]),
        max(mm_tl[1] + pt_height, br[1] + BR_OFFSET[1])
    )
    return mm_tl, mm_br


def crop_header(frame, corners):
    """Returns the minimap window's map-name header (icon and name), or None."""

    (x1, y1), (x2, _) = corners
    top, bottom = y1 - HEADER_TOP, y1 - HEADER_BOTTOM
    if top < 0 or bottom <= top or x2 <= x1:
        return None
    return frame[top:bottom, x1:x2]


def crop_minimap(frame, corners):
    (x1, y1), (x2, y2) = corners
    return frame[y1:y2, x1:x2]


def find_player(minimap, threshold=PLAYER_MATCH_THRESHOLD):
    """Returns the pixel position of the player's dot inside MINIMAP, or None."""

    matches = utils.multi_match(minimap, player_template(), threshold=threshold)
    return matches[0] if matches else None


def relative_position(point, minimap):
    """
    Converts a pixel position inside MINIMAP to Auto Maple's relative coordinates:
    x in [0, 1] and y scaled by the same unit as x.
    """

    height, width = minimap.shape[:2]
    ratio = width / height
    return point[0] / width, point[1] / ratio / height
