"""
Local database of learned maps.

Each map is one JSON file in resources/maps/. A map is recognized from its minimap: the
minimap image is shrunk to a small grayscale "fingerprint" and compared with the saved
ones. Maps learned since December 2026 also save two pictures next to the JSON file:
<id>_header.png (the map name from the minimap window's header) and <id>_minimap.png.
Recognition compares the header first, since the name is unique and never changes,
then the minimap picture; both comparisons tolerate the crop shifting by a few pixels.
Older records only have the fingerprint. A record holds the platforms and the moves between them (links) that the map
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
HEADER_THRESHOLD = 0.93         # Header picture match needed to call it the same map
IMAGE_THRESHOLD = 0.85          # Minimap picture match, when there is no header
SHIFT_MARGIN = 4                # Pixels the crop may have shifted by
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


def image_path(map_id, kind):
    """KIND is 'header' or 'minimap'."""

    return os.path.join(MAP_DIR, f'{map_id}_{kind}.png')


def _gray(image):
    if image is None:
        return None
    image = _mask_dots(image) if image.ndim == 3 else image
    return image if image.ndim == 2 else cv2.cvtColor(np.ascontiguousarray(image), cv2.COLOR_BGR2GRAY)


def match_image(stored, live, margin=SHIFT_MARGIN):
    """
    How well picture STORED appears in picture LIVE (-1 to 1), allowing either to be
    shifted by up to MARGIN pixels. Both are grayscale.
    """

    if stored is None or live is None:
        return None
    h, w = stored.shape[:2]
    if h <= 2 * margin + 4 or w <= 2 * margin + 4:
        return None
    template = stored[margin:h - margin, margin:w - margin]
    if live.shape[0] < template.shape[0] or live.shape[1] < template.shape[1]:
        return -1.0
    if float(template.std()) < 1e-3:
        return -1.0                 # A blank picture says nothing
    result = cv2.matchTemplate(live, template, cv2.TM_CCOEFF_NORMED)
    return float(np.nan_to_num(result).max())


_image_cache = {}


def load_image(map_id, kind):
    path = image_path(map_id, kind)
    if not os.path.isfile(path):
        return None
    key = (path, os.path.getmtime(path))
    if key not in _image_cache:
        _image_cache[key] = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    return _image_cache[key]


def load_all():
    records = []
    if not os.path.isdir(MAP_DIR):
        return records
    for file in sorted(os.listdir(MAP_DIR)):
        if file.endswith('.json'):
            with open(os.path.join(MAP_DIR, file), 'r', encoding='utf-8') as f:
                records.append(json.load(f))
    return records


def score_record(record, minimap, header=None):
    """
    Compares a saved map with what is on screen.
    :return:    (score, threshold, method). The map matches if score >= threshold.
    """

    height, width = minimap.shape[:2]
    rw, rh = record.get('size', (0, 0))
    if abs(rw - width) > SIZE_TOLERANCE or abs(rh - height) > SIZE_TOLERANCE:
        return -1.0, 1.0, 'size'
    stored_header = load_image(record['id'], 'header')
    if stored_header is not None and header is not None:
        score = match_image(stored_header, _gray(header))
        if score is not None:
            return score, HEADER_THRESHOLD, 'header'
    stored_minimap = load_image(record['id'], 'minimap')
    if stored_minimap is not None:
        score = match_image(stored_minimap, _gray(minimap))
        if score is not None:
            return score, IMAGE_THRESHOLD, 'minimap'
    if 'fingerprint' in record:
        return similarity(fingerprint(minimap), record['fingerprint']), MATCH_THRESHOLD, 'fingerprint'
    return -1.0, 1.0, 'none'


def identify(minimap, records=None, header=None, report=None):
    """
    Finds the saved map that MINIMAP (and the minimap window's HEADER) shows.
    :param report:  Optional list; gets one (name, score, threshold, method) per saved map.
    :return:        (record, score) for the best match, or (None, best_score) if none is close enough.
    """

    records = load_all() if records is None else records
    best, best_margin, best_score = None, None, -1.0
    for record in records:
        score, threshold, method = score_record(record, minimap, header)
        if report is not None:
            report.append((record.get('name', record['id']), score, threshold, method))
        best_score = max(best_score, score)
        if score >= threshold and (best_margin is None or score - threshold > best_margin):
            best, best_margin = record, score - threshold
    if best is not None:
        return best, score_record(best, minimap, header)[0]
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


def save(record, minimap=None, header=None):
    """Saves RECORD. Pictures are written when given (and when the record has none yet)."""

    os.makedirs(MAP_DIR, exist_ok=True)
    with open(path_for(record['id']), 'w', encoding='utf-8') as f:
        json.dump(record, f, indent=1)
    for kind, image in (('minimap', minimap), ('header', header)):
        if image is not None and image.size:
            cv2.imwrite(image_path(record['id'], kind), _gray(image))


def delete(map_id):
    for path in (path_for(map_id), image_path(map_id, 'header'), image_path(map_id, 'minimap')):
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
