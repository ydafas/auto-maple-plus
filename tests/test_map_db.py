"""Map recognition from minimap fingerprints, using the two real Classic screenshots."""

import os

import cv2
import numpy as np
import pytest

from src.common import map_db
from src.detection import minimap

SHOTS = os.path.join('assets', 'classic', 'screenshots')


def _minimap(name):
    frame = cv2.imread(os.path.join(SHOTS, name))
    return minimap.crop_minimap(frame, minimap.find_minimap(frame)).copy()


@pytest.fixture
def map_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(map_db, 'MAP_DIR', str(tmp_path))
    return tmp_path


def test_maps_are_told_apart_and_recognized(map_dir):
    deep, south = _minimap('deep_forest.png'), _minimap('southern_forest.png')
    rec_deep = map_db.new_record(deep, 'Deep Forest')
    map_db.save(rec_deep)
    rec_south = map_db.new_record(south, 'Southern Forest I')
    map_db.save(rec_south)

    found, score = map_db.identify(deep)
    assert found['name'] == 'Deep Forest' and score > 0.99
    found, _ = map_db.identify(south)
    assert found['name'] == 'Southern Forest I'
    assert map_db.similarity(rec_deep['fingerprint'], rec_south['fingerprint']) < map_db.MATCH_THRESHOLD


def test_player_dot_moving_does_not_change_the_map(map_dir):
    deep = _minimap('deep_forest.png')
    map_db.save(map_db.new_record(deep, 'Deep Forest'))
    moved = deep.copy()
    dot = moved[25:35, 50:62].copy()            # the yellow player dot area
    moved[25:35, 50:62] = moved[60:70, 50:62]   # erase it
    moved[80:90, 20:32] = dot                   # and draw it elsewhere
    found, score = map_db.identify(moved)
    assert found is not None and score >= map_db.MATCH_THRESHOLD


def test_unknown_map(map_dir):
    rng = np.random.default_rng(3)
    noise = rng.integers(0, 255, size=(112, 132, 3), dtype=np.uint8)
    map_db.save(map_db.new_record(_minimap('deep_forest.png'), 'Deep Forest'))
    found, _ = map_db.identify(noise)
    assert found is None


def _record():
    return {'platforms': [{'id': 0, 'y': 0.2, 'x_min': 0.1, 'x_max': 0.4},
                          {'id': 1, 'y': 0.3, 'x_min': 0.2, 'x_max': 0.6},
                          {'id': 2, 'y': 0.4, 'x_min': 0.5, 'x_max': 0.9}],
            'links': [{'from': 0, 'to': 1, 'kind': 'down', 'depart_x': 0.3, 'arrive_x': 0.3},
                      {'from': 1, 'to': 2, 'kind': 'down', 'depart_x': 0.55, 'arrive_x': 0.55},
                      {'from': 2, 'to': 0, 'kind': 'rope', 'depart_x': 0.6, 'arrive_x': 0.35}]}


def test_platform_lookup_and_paths():
    record = _record()
    assert map_db.platform_at(record, (0.25, 0.205))['id'] == 0
    assert map_db.platform_at(record, (0.95, 0.4)) is None
    path = map_db.find_path(record, 0, 2)
    assert [l['to'] for l in path] == [1, 2]
    assert map_db.find_path(record, 2, 1)[0]['kind'] == 'rope'
    assert map_db.reachable(record, 1) == {0, 1, 2}
    assert map_db.find_path(record, 1, 1) == []


def _window(path, shift=(0, 0)):
    """Header and minimap crops from a frame, with the calibration shifted by SHIFT."""

    frame = cv2.imread(path)
    tl, br = minimap.find_minimap(frame)
    dx, dy = shift
    corners = ((tl[0] + dx, tl[1] + dy), (br[0] + dx, br[1] + dy))
    return minimap.crop_minimap(frame, corners).copy(), minimap.crop_header(frame, corners).copy()


ELLINIA = os.path.join('tests', 'fixtures', 'minimap_window_forest_south_of_ellinia.png')


def test_header_tells_apart_maps_on_the_same_street(map_dir):
    ell_map, ell_head = _window(ELLINIA)
    south_map, south_head = _window(os.path.join(SHOTS, 'southern_forest.png'))
    ell = map_db.new_record(ell_map, 'Forest South of Ellinia')
    map_db.save(ell, ell_map, ell_head)
    south = map_db.new_record(south_map, 'Southern Forest I')
    map_db.save(south, south_map, south_head)

    found, score = map_db.identify(ell_map, header=ell_head)
    assert found['name'] == 'Forest South of Ellinia' and score > 0.95
    found, _ = map_db.identify(south_map, header=south_head)
    assert found['name'] == 'Southern Forest I'


def test_recognition_survives_the_calibration_shifting(map_dir):
    ell_map, ell_head = _window(ELLINIA)
    map_db.save(map_db.new_record(ell_map, 'Ellinia'), ell_map, ell_head)
    for shift in ((2, 0), (0, 2), (-3, 1), (3, -3)):
        shifted_map, shifted_head = _window(ELLINIA, shift)
        found, score = map_db.identify(shifted_map, header=shifted_head)
        assert found is not None, (shift, score)
        found, score = map_db.identify(shifted_map)        # Minimap picture alone
        assert found is not None, (shift, score)


def test_report_lists_every_map(map_dir):
    ell_map, ell_head = _window(ELLINIA)
    map_db.save(map_db.new_record(ell_map, 'Ellinia'), ell_map, ell_head)
    report = []
    map_db.identify(ell_map, header=ell_head, report=report)
    assert report[0][0] == 'Ellinia' and report[0][3] == 'header'


def test_delete_removes_pictures(map_dir):
    ell_map, ell_head = _window(ELLINIA)
    rec = map_db.new_record(ell_map, 'Ellinia')
    map_db.save(rec, ell_map, ell_head)
    assert os.path.isfile(map_db.image_path(rec['id'], 'header'))
    map_db.delete(rec['id'])
    assert not os.listdir(map_dir)
