"""
Local database of learned maps.

Each map is one JSON file in resources/maps/. A map is recognized from its minimap: the
minimap image is shrunk to a small grayscale "fingerprint" and compared with the saved
ones. A record holds the platforms and the moves between them (links) that the map
learner recorded while you walked the map. All positions use Auto Maple's relative
minimap coordinates (x from 0 to 1 across the minimap, y scaled by the same unit).

Record format:
    {
      "id": "map_3",
      "name": "Southern Forest I",
      "size": [200, 112],                 # minimap map-area size in pixels
      "fingerprint": [...],               # FP_W * FP_H floats
      "platforms": [{"id": 0, "y": 0.25, "x_min": 0.41, "x_max": 0.62}, ...],
      "links": [{"from": 0, "to": 1, "kind": "up", "depart_x": 0.5,
                 "arrive_x": 0.52, "count": 3}, ...]
    }
Link kinds: 'up' (jump up), 'down' (drop down), 'across' (jump sideways), 'rope'.
"""

import json
import os

import cv2
import numpy as np

MAP_DIR = os.path.join('resources', 'maps')

FP_W, FP_H = 32, 18
MATCH_THRESHOLD = 0.9           # Fingerprint correlation needed to call it the same map
SIZE_TOLERANCE = 4              # Pixels the minimap size may differ by


def _mask_dots(minimap):
    """Paints over moving minimap dots (players, NPC markers) so they don't change the fingerprint."""

    hsv = cv2.cvtColor(np.ascontiguousarray(minimap[:, :, :3]), cv2.COLOR_BGR2HSV)
    yellow = cv2.inRange(hsv, (20, 150, 180), (35, 255, 255))
    red = cv2.inRange(hsv, (0, 200, 180), (8, 255, 255)) | cv2.inRange(hsv, (172, 200, 180), (179, 255, 255))
    mask = cv2.dilate(yellow | red, np.ones((5, 5), np.uint8))
    if not mask.any():
        return minimap[:, :, :3]
    return cv2.inpaint(np.ascontiguousarray(minimap[:, :, :3]), mask, 3, cv2.INPAINT_TELEA)


def fingerprint(minimap):
    """Returns the fingerprint of a minimap image as a zero-mean, unit-length float vector."""

    clean = _mask_dots(minimap)
    gray = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, (FP_W, FP_H), interpolation=cv2.INTER_AREA).astype(np.float32).ravel()
    small -= small.mean()
    norm = np.linalg.norm(small)
    return small / norm if norm > 0 else small


def similarity(fp_a, fp_b):
    a, b = np.asarray(fp_a, np.float32), np.asarray(fp_b, np.float32)
    if a.shape != b.shape:
        return -1.0
    return float(np.dot(a, b))


def path_for(map_id):
    return os.path.join(MAP_DIR, f'{map_id}.json')


def load_all():
    records = []
    if not os.path.isdir(MAP_DIR):
        return records
    for file in sorted(os.listdir(MAP_DIR)):
        if file.endswith('.json'):
            with open(os.path.join(MAP_DIR, file), 'r', encoding='utf-8') as f:
                records.append(json.load(f))
    return records


def identify(minimap, records=None):
    """
    Finds the saved map that MINIMAP shows.
    :return:    (record, score) for the best match, or (None, best_score) if none is close enough.
    """

    records = load_all() if records is None else records
    height, width = minimap.shape[:2]
    fp = fingerprint(minimap)
    best, best_score = None, -1.0
    for record in records:
        rw, rh = record.get('size', (0, 0))
        if abs(rw - width) > SIZE_TOLERANCE or abs(rh - height) > SIZE_TOLERANCE:
            continue
        score = similarity(fp, record['fingerprint'])
        if score > best_score:
            best, best_score = record, score
    if best is not None and best_score >= MATCH_THRESHOLD:
        return best, best_score
    return None, best_score


def new_record(minimap, name=None):
    existing = {r['id'] for r in load_all()}
    n = 1
    while f'map_{n}' in existing:
        n += 1
    height, width = minimap.shape[:2]
    return {
        'id': f'map_{n}',
        'name': name or f'Map {n}',
        'size': [width, height],
        'fingerprint': [round(float(v), 5) for v in fingerprint(minimap)],
        'platforms': [],
        'links': [],
    }


def save(record):
    os.makedirs(MAP_DIR, exist_ok=True)
    with open(path_for(record['id']), 'w', encoding='utf-8') as f:
        json.dump(record, f, indent=1)


def delete(map_id):
    path = path_for(map_id)
    if os.path.isfile(path):
        os.remove(path)


#################################
#        Record helpers         #
#################################
def platform_at(record, pos, y_tolerance=0.02, x_margin=0.02):
    """Returns the platform POS is standing on, or None."""

    if pos is None:
        return None
    x, y = pos
    best, best_dy = None, None
    for p in record['platforms']:
        dy = abs(p['y'] - y)
        if dy <= y_tolerance and p['x_min'] - x_margin <= x <= p['x_max'] + x_margin:
            if best_dy is None or dy < best_dy:
                best, best_dy = p, dy
    return best


def platform_by_id(record, platform_id):
    for p in record['platforms']:
        if p['id'] == platform_id:
            return p
    return None


def find_path(record, start_id, goal_id):
    """Breadth-first search over links. Returns the list of links to follow, or None."""

    if start_id == goal_id:
        return []
    graph = {}
    for link in record['links']:
        graph.setdefault(link['from'], []).append(link)
    frontier = [start_id]
    came_from = {start_id: None}
    while frontier:
        nxt = []
        for node in frontier:
            for link in graph.get(node, []):
                if link['to'] in came_from:
                    continue
                came_from[link['to']] = link
                if link['to'] == goal_id:
                    path = []
                    cur = goal_id
                    while came_from[cur] is not None:
                        path.append(came_from[cur])
                        cur = came_from[cur]['from']
                    return path[::-1]
                nxt.append(link['to'])
        frontier = nxt
    return None


def reachable(record, start_id):
    """IDs of every platform reachable from START_ID (including itself)."""

    seen = {start_id}
    frontier = [start_id]
    while frontier:
        node = frontier.pop()
        for link in record['links']:
            if link['from'] == node and link['to'] not in seen:
                seen.add(link['to'])
                frontier.append(link['to'])
    return seen
