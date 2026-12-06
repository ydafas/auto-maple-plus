"""
Checks detection against real Classic World screenshots, if you have added any.

Put full game-window screenshots in assets/classic/screenshots/ (PNG). Each one should
show the minimap with your character on it. These tests are skipped when the folder is
empty.
"""

import glob
import os

import cv2
import pytest

from src.detection import minimap

SHOTS = sorted(p for p in glob.glob(os.path.join('assets', 'classic', 'screenshots', '*.png'))
               if not p.endswith('_detected.png'))


@pytest.mark.skipif(not SHOTS, reason='No Classic screenshots in assets/classic/screenshots/')
@pytest.mark.parametrize('path', SHOTS)
def test_player_found_on_minimap(path):
    frame = cv2.imread(path)
    assert frame is not None, path
    crop = minimap.crop_minimap(frame, minimap.find_minimap(frame))
    assert crop.size > 0, f'Minimap not found in {path}'
    assert minimap.find_player(crop) is not None, f'Player dot not found in {path}'
