"""Character location from the name tag, and motion-based monster detection."""

import os

import cv2
import numpy as np

from src.detection import monsters

SHOTS = os.path.join('assets', 'classic', 'screenshots')


def test_name_tag_found_in_both_screenshots():
    deep = cv2.imread(os.path.join(SHOTS, 'deep_forest.png'))
    south = cv2.imread(os.path.join(SHOTS, 'southern_forest.png'))
    x, y = monsters.locate_player(deep)
    assert abs(x - 683) <= 4 and abs(y - 579) <= 4
    x, y = monsters.locate_player(south)
    assert abs(x - 956) <= 4 and abs(y - 528) <= 4      # not the HUD copy of the name


def _scene():
    rng = np.random.default_rng(5)
    return rng.integers(30, 70, size=(800, 1344, 3), dtype=np.uint8)


def test_moving_monster_is_found():
    a = _scene()
    b = a.copy()
    cv2.rectangle(a, (500, 480), (540, 520), (40, 200, 40), -1)     # monster, frame 1
    cv2.rectangle(b, (506, 482), (546, 520), (40, 200, 40), -1)     # moved a little
    player = (700, 520)
    blobs = monsters.find_motion(a, b, player)
    targets = monsters.targets_in_range(blobs, player, h_range=320, v_range=70)
    assert len(targets) == 1 and targets[0][0] < 0                   # to the left


def test_player_hud_and_far_motion_ignored():
    a = _scene()
    b = a.copy()
    player = (700, 520)
    cv2.circle(b, (705, 480), 15, (255, 255, 255), -1)              # own animation
    cv2.rectangle(b, (300, 700), (360, 760), (0, 0, 255), -1)       # chat box (HUD)
    cv2.rectangle(b, (1200, 200), (1240, 240), (0, 0, 255), -1)     # far away, high up
    blobs = monsters.find_motion(a, b, player)
    assert monsters.targets_in_range(blobs, player, 320, 70) == []


def test_camera_movement_is_detected():
    a = cv2.imread(os.path.join(SHOTS, 'deep_forest.png'))
    for shift in (3, 8):
        b = np.roll(a, shift, axis=1)
        assert monsters.find_motion(a, b, (683, 579)) is None, shift


def test_still_scene_has_no_targets():
    a = cv2.imread(os.path.join(SHOTS, 'deep_forest.png'))
    blobs = monsters.find_motion(a, a.copy(), (683, 579))
    assert blobs == []


def test_make_name_tag_template():
    crop = np.zeros((20, 80, 3), np.uint8)
    cv2.putText(crop, 'Name', (5, 15), cv2.FONT_HERSHEY_PLAIN, 1, (255, 255, 255), 1)
    template = monsters.make_name_tag_template(crop)
    assert template is not None and template.shape[0] <= 20 and template.max() == 255


def test_real_mushroom_moving_is_a_target():
    """Shift one of the real mushrooms a few pixels, as its idle animation would."""
    a = cv2.imread(os.path.join(SHOTS, 'deep_forest.png'))
    b = a.copy()
    mushroom = a[402:458, 410:470].copy()           # mushroom on the left ledge
    b[402:458, 414:474] = mushroom
    player = monsters.locate_player(a)
    blobs = monsters.find_motion(a, b, player)
    targets = monsters.targets_in_range(blobs, player, h_range=320, v_range=200)
    assert targets and targets[0][0] < 0
