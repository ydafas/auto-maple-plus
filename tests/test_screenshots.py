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


@pytest.mark.skipif(not SHOTS, reason='No Classic screenshots in assets/classic/screenshots/')
@pytest.mark.parametrize('path', SHOTS)
def test_bars_located_and_read(path):
    from src.detection import bars
    frame = cv2.imread(path)
    for bar, reader in (('hp', bars.read_hp), ('mp', bars.read_mp)):
        assert bars.locate(frame, bar) is not None, f'{bar.upper()} label not found in {path}'
        value = reader(frame)
        assert value is not None and 0.0 <= value <= 1.0, (bar, value)


DEEP_FOREST = os.path.join('assets', 'classic', 'screenshots', 'deep_forest.png')


@pytest.mark.skipif(not os.path.exists(DEEP_FOREST), reason='Reference screenshot missing')
def test_reference_screenshot_values():
    """Level 17 Magician in Deep Forest: HP 456/456, MP 597/617, player on the top ledge."""
    from src.detection import bars
    frame = cv2.imread(DEEP_FOREST)
    corners = minimap.find_minimap(frame)
    assert corners == ((15, 112), (147, 224))
    crop = minimap.crop_minimap(frame, corners)
    x, y = minimap.relative_position(minimap.find_player(crop), crop)
    assert x == pytest.approx(0.42, abs=0.03) and y == pytest.approx(0.23, abs=0.03)
    assert bars.read_hp(frame) == pytest.approx(456 / 456, abs=0.03)
    assert bars.read_mp(frame) == pytest.approx(597 / 617, abs=0.03)


@pytest.mark.skipif(not os.path.exists(DEEP_FOREST), reason='Reference screenshot missing')
@pytest.mark.parametrize('fill', [0.2, 0.5, 0.8])
def test_partly_empty_hp_bar(fill):
    """Simulates lost HP by painting the right part of the bar with the empty-bar gray."""
    from src.detection import bars
    frame = cv2.imread(DEEP_FOREST)
    x, y, w, h = bars.locate(frame, 'hp')
    frame[y:y + h, x + int(w * fill):x + w] = (192, 192, 192)
    assert bars.read_hp(frame) == pytest.approx(fill, abs=0.03)
