"""HP/MP bar reading on synthetic bars."""

import numpy as np
import pytest

from src.detection import bars

RED = (40, 40, 220)      # BGR
BLUE = (220, 90, 30)
EMPTY = (60, 60, 60)


def _bar(fill, color, width=200, height=10):
    image = np.zeros((height, width, 3), np.uint8)
    image[:] = EMPTY
    image[:, :int(width * fill)] = color
    return image


def _frame_with(bar, x=50, y=300):
    frame = np.zeros((400, 400, 3), np.uint8)
    frame[y:y + bar.shape[0], x:x + bar.shape[1]] = bar
    return frame, [x, y, bar.shape[1], bar.shape[0]]


@pytest.mark.parametrize('fill', [0.0, 0.25, 0.5, 0.9, 1.0])
def test_hp_reading(fill):
    frame, region = _frame_with(_bar(fill, RED))
    assert bars.read_hp(frame, region) == pytest.approx(fill, abs=0.02)


@pytest.mark.parametrize('fill', [0.1, 0.6, 1.0])
def test_mp_reading(fill):
    frame, region = _frame_with(_bar(fill, BLUE))
    assert bars.read_mp(frame, region) == pytest.approx(fill, abs=0.02)


def test_hp_ignores_blue_and_specks():
    bar = _bar(0.4, RED)
    bar[:, 190:192] = RED            # a stray red speck near the right edge
    frame, region = _frame_with(bar)
    assert bars.read_hp(frame, region) == pytest.approx(0.4, abs=0.02)
    assert bars.read_mp(frame, region) == 0.0


def test_bgra_frames_work():
    frame, region = _frame_with(_bar(0.5, RED))
    bgra = np.dstack([frame, np.full(frame.shape[:2], 255, np.uint8)])
    assert bars.read_hp(bgra, region) == pytest.approx(0.5, abs=0.02)


def test_unset_region_returns_none():
    frame = np.zeros((10, 10, 3), np.uint8)
    assert bars.read_hp(frame, [0, 0, 0, 0]) is None
    assert bars.read_hp(None, [0, 0, 5, 5]) is None


def test_real_status_bar_with_low_mp():
    """Real Classic status bar (HP 456/456, MP 72/617), padded into a full-size window."""
    import os
    import cv2
    strip = cv2.imread(os.path.join('tests', 'fixtures', 'status_bar_mp_72_of_617.png'))
    frame = np.zeros((801, 1367, 3), np.uint8)
    frame[801 - strip.shape[0]:, :strip.shape[1]] = strip
    assert bars.read_hp(frame) == pytest.approx(456 / 456, abs=0.02)
    assert bars.read_mp(frame) == pytest.approx(72 / 617, abs=0.02)
