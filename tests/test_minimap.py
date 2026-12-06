"""Minimap and player detection on a synthetic screenshot built from the real templates."""

import numpy as np

from src.common import templates, utils
from src.detection import minimap


def _paste(canvas, image, x, y):
    h, w = image.shape
    canvas[y:y + h, x:x + w] = image


def _synthetic_screen(player_xy):
    """A gray 'game window' with the minimap corners and the player dot pasted in."""

    rng = np.random.default_rng(0)
    screen = rng.integers(40, 80, size=(768, 1366), dtype=np.uint8)
    tl, br = minimap.corner_templates()
    player = minimap.player_template()

    mm_x, mm_y, mm_w, mm_h = 10, 10, 260, 160
    _paste(screen, tl, mm_x, mm_y)
    _paste(screen, br, mm_x + mm_w - br.shape[1], mm_y + mm_h - br.shape[0])
    _paste(screen, player, mm_x + player_xy[0], mm_y + player_xy[1])
    return screen


def test_find_minimap_and_player():
    screen = _synthetic_screen((120, 70))
    corners = minimap.find_minimap(screen)
    (x1, y1), (x2, y2) = corners
    assert x2 > x1 and y2 > y1

    crop = minimap.crop_minimap(screen, corners)
    pos = minimap.find_player(crop)
    assert pos is not None

    rel = minimap.relative_position(pos, crop)
    assert 0 <= rel[0] <= 1
    assert rel[1] >= 0


def test_no_player_returns_none():
    rng = np.random.default_rng(1)
    empty = rng.integers(40, 80, size=(150, 250), dtype=np.uint8)
    assert minimap.find_player(empty) is None


def test_multi_match_tolerates_missing_template_and_frame():
    frame = np.zeros((10, 10, 3), np.uint8)
    assert utils.multi_match(frame, None) == []
    assert utils.multi_match(None, np.zeros((2, 2), np.uint8)) == []
