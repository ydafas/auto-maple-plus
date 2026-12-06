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
