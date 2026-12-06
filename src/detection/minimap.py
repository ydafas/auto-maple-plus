"""
Pure image functions for finding the minimap and the player's dot.

These have no Windows dependencies, so they can be tested offline against saved
screenshots (see tests/test_screenshots.py and tools/detect_screenshot.py).
"""

from src.common import templates, utils

# Minimap frame offsets in pixels. They depend on the game's UI skin; if the outline
# drawn by tools/detect_screenshot.py is shifted, adjust these for Classic World.
MINIMAP_TOP_BORDER = 5          # Distance from the top-left template to the map area
MINIMAP_BOTTOM_BORDER = 9       # Thickness of the other three borders

PLAYER_MATCH_THRESHOLD = 0.8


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
    mm_tl = (tl[0] + MINIMAP_BOTTOM_BORDER, tl[1] + MINIMAP_TOP_BORDER)
    mm_br = (
        max(mm_tl[0] + pt_width, br[0] - MINIMAP_BOTTOM_BORDER),
        max(mm_tl[1] + pt_height, br[1] - MINIMAP_BOTTOM_BORDER)
    )
    return mm_tl, mm_br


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
