"""
Learns a map's platforms and the moves between them from the player's positions.

While learning is on, the player's minimap position is fed in about 10 times a second.
A position counts as "standing" (grounded) when it has barely changed over a short
window: jumping and climbing change the position, standing or walking on flat ground
does not change y. Standing positions are grouped into platforms (same height,
continuous x range). Each time the player stands on a different platform than before,
the move in between is saved as a link, so the explorer can repeat it.

No Windows or game dependencies: everything here works on recorded positions.
"""

import time

# Positions are relative minimap coordinates. One minimap pixel is about 0.005-0.008.
GROUND_WINDOW = 0.35        # Seconds y must stay steady to count as standing
GROUND_Y_EPS = 0.004        # Max y change within the window while standing
PLATFORM_Y_MERGE = 0.012    # Standing points closer than this in y are the same height
PLATFORM_X_GAP = 0.04       # A gap wider than this splits one height into two platforms
MIN_PLATFORM_POINTS = 3     # Ignore heights seen fewer times than this
ROPE_X_EPS = 0.006          # x barely changes while climbing a rope
LINK_DY = 0.012             # y difference that makes a move 'up' or 'down'


class MapLearner:
    def __init__(self):
        self.samples = []           # (t, x, y) of every position fed in
        self.grounded = []          # (t, x, y) of standing positions

    def reset(self):
        self.samples.clear()
        self.grounded.clear()

    def feed(self, pos, t=None):
        """Adds one player position POS = (x, y)."""

        if pos is None:
            return
        t = time.time() if t is None else t
        self.samples.append((t, float(pos[0]), float(pos[1])))
        window = [s for s in self.samples[-40:] if t - s[0] <= GROUND_WINDOW]
        if len(window) >= 3 and t - window[0][0] >= GROUND_WINDOW * 0.8:
            ys = [s[2] for s in window]
            if max(ys) - min(ys) <= GROUND_Y_EPS:
                # The whole steady window was on the ground, including its first samples
                last = self.grounded[-1][0] if self.grounded else float('-inf')
                self.grounded.extend(s for s in window if s[0] > last)

    #################################
    #           Platforms           #
    #################################
    def platforms(self, existing=None):
        """
        Groups standing positions into platforms, merged with EXISTING ones if given.
        :return:    A list of {'id', 'y', 'x_min', 'x_max'} dicts.
        """

        points = [(x, y) for _, x, y in self.grounded]
        for p in existing or []:
            # Existing platforms count as points along their range so they survive merging
            for x in _spread(p['x_min'], p['x_max']):
                points.extend([(x, p['y'])] * MIN_PLATFORM_POINTS)
        if not points:
            return []

        # 1. Group by height
        points.sort(key=lambda p: p[1])
        levels, current = [], [points[0]]
        for p in points[1:]:
            if p[1] - current[-1][1] <= PLATFORM_Y_MERGE:
                current.append(p)
            else:
                levels.append(current)
                current = [p]
        levels.append(current)

        # 2. Split each height by gaps in x
        result = []
        for level in levels:
            if len(level) < MIN_PLATFORM_POINTS:
                continue
            level.sort(key=lambda p: p[0])
            segment = [level[0]]
            for p in level[1:]:
                if p[0] - segment[-1][0] > PLATFORM_X_GAP:
                    result.append(segment)
                    segment = [p]
                else:
                    segment.append(p)
            result.append(segment)

        platforms = []
        for segment in result:
            if len(segment) < MIN_PLATFORM_POINTS:
                continue
            ys = sorted(p[1] for p in segment)
            platforms.append({
                'y': round(ys[len(ys) // 2], 4),
                'x_min': round(min(p[0] for p in segment), 4),
                'x_max': round(max(p[0] for p in segment), 4),
            })
        platforms.sort(key=lambda p: (p['y'], p['x_min']))
        for i, p in enumerate(platforms):
            p['id'] = i
        return platforms

    #################################
    #             Links             #
    #################################
    def links(self, platforms, existing=None):
        """
        Finds the moves made between platforms.
        :param platforms:   Platforms from platforms().
        :param existing:    Links already saved for this map (merged by from/to/kind).
        :return:            A list of link dicts.
        """

        def on_platform(x, y):
            best = None
            for p in platforms:
                if abs(p['y'] - y) <= PLATFORM_Y_MERGE and p['x_min'] - 0.01 <= x <= p['x_max'] + 0.01:
                    if best is None or abs(p['y'] - y) < abs(best['y'] - y):
                        best = p
            return best

        found = {}
        for link in existing or []:
            key = (link['from'], link['to'], link['kind'])
            found[key] = dict(link)

        previous = None             # (platform, last grounded sample on it)
        for sample in self.grounded:
            t, x, y = sample
            platform = on_platform(x, y)
            if platform is None:
                continue
            if previous and platform['id'] != previous[0]['id']:
                start, end = previous[1], sample
                kind = self._kind(previous[0], platform, start[0], end[0])
                key = (previous[0]['id'], platform['id'], kind)
                if key in found:
                    link = found[key]
                    n = link.get('count', 1)
                    link['depart_x'] = round((link['depart_x'] * n + start[1]) / (n + 1), 4)
                    link['arrive_x'] = round((link['arrive_x'] * n + end[1]) / (n + 1), 4)
                    link['count'] = n + 1
                else:
                    found[key] = {'from': previous[0]['id'], 'to': platform['id'], 'kind': kind,
                                  'depart_x': round(start[1], 4), 'arrive_x': round(end[1], 4),
                                  'count': 1}
            previous = (platform, sample)
        return list(found.values())

    def _kind(self, src, dst, t_start, t_end):
        """Classifies the move between SRC and DST using the samples taken in between."""

        between = [s for s in self.samples if t_start < s[0] < t_end]
        dy = dst['y'] - src['y']
        if dy < -LINK_DY and len(between) >= 4:
            # Climbing: a run of samples where x stays put and y keeps going up (smaller)
            run = 0
            for a, b in zip(between, between[1:]):
                if abs(b[1] - a[1]) <= ROPE_X_EPS * 0.5 and b[2] < a[2]:
                    run += 1
                    if run >= 3:
                        return 'rope'
                else:
                    run = 0
        if dy < -LINK_DY:
            return 'up'
        if dy > LINK_DY:
            return 'down'
        return 'across'


def apply_to(learner, record):
    """
    Merges what LEARNER recorded into map RECORD (in place): platforms are re-clustered
    together with the saved ones, saved links are re-pointed at the new platform IDs,
    and new links are added.
    :return:    (number of platforms, number of links) after merging.
    """

    old_platforms = record.get('platforms', [])
    new_platforms = learner.platforms(existing=old_platforms)

    def new_id_for(old):
        cx = (old['x_min'] + old['x_max']) / 2
        for p in new_platforms:
            if abs(p['y'] - old['y']) <= PLATFORM_Y_MERGE and p['x_min'] - 0.01 <= cx <= p['x_max'] + 0.01:
                return p['id']
        return None

    id_map = {p['id']: new_id_for(p) for p in old_platforms}
    remapped = []
    for link in record.get('links', []):
        a, b = id_map.get(link['from']), id_map.get(link['to'])
        if a is not None and b is not None and a != b:
            remapped.append(dict(link, **{'from': a, 'to': b}))

    record['platforms'] = new_platforms
    record['links'] = learner.links(new_platforms, existing=remapped)
    return len(record['platforms']), len(record['links'])


def _spread(x_min, x_max, step=0.02):
    xs, x = [], x_min
    while x < x_max:
        xs.append(round(x, 4))
        x += step
    xs.append(x_max)
    return xs
