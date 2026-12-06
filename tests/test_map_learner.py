"""Learning platforms and moves from a simulated walk."""

from src.common.map_learner import MapLearner, apply_to


def _walk(learner, t, x0, x1, y, speed=0.1, dt=0.1):
    """Walk along height Y from X0 to X1. Returns the time at the end."""
    steps = max(1, int(abs(x1 - x0) / (speed * dt)))
    for i in range(steps + 1):
        learner.feed((x0 + (x1 - x0) * i / steps, y), t)
        t += dt
    for _ in range(6):                  # stand still briefly at the end
        learner.feed((x1, y), t)
        t += dt
    return t


def _fall(learner, t, x, y0, y1, dt=0.1):
    for i in range(1, 5):
        learner.feed((x + 0.01 * i, y0 + (y1 - y0) * i / 4), t)
        t += dt
    return t


def _climb(learner, t, x, y0, y1, dt=0.1):
    steps = 8
    for i in range(1, steps + 1):
        learner.feed((x, y0 + (y1 - y0) * i / steps), t)
        t += dt
    return t


def test_platforms_and_links_from_a_walk():
    learner = MapLearner()
    t = 0.0
    t = _walk(learner, t, 0.10, 0.40, 0.20)      # top platform
    t = _fall(learner, t, 0.40, 0.20, 0.30)      # drop down
    t = _walk(learner, t, 0.44, 0.70, 0.30)      # lower platform
    t = _walk(learner, t, 0.70, 0.55, 0.30)
    t = _climb(learner, t, 0.55, 0.30, 0.20)     # rope back up
    t = _walk(learner, t, 0.55, 0.15, 0.20)

    platforms = learner.platforms()
    assert len(platforms) == 2
    top, low = platforms
    assert abs(top['y'] - 0.20) < 0.005 and top['x_min'] <= 0.12 and top['x_max'] >= 0.5
    assert abs(low['y'] - 0.30) < 0.005

    links = {(l['from'], l['to']): l for l in learner.links(platforms)}
    assert links[(top['id'], low['id'])]['kind'] == 'down'
    assert links[(low['id'], top['id'])]['kind'] == 'rope'


def test_jumping_is_not_standing():
    learner = MapLearner()
    t = 0.0
    for i in range(30):                 # constant bouncing in y
        learner.feed((0.5, 0.3 - 0.02 * (i % 4)), t)
        t += 0.1
    assert learner.grounded == []


def test_apply_to_merges_with_saved_record():
    learner = MapLearner()
    t = _walk(learner, 0.0, 0.1, 0.3, 0.2)
    record = {'platforms': [], 'links': []}
    apply_to(learner, record)
    assert len(record['platforms']) == 1

    learner2 = MapLearner()
    t = _walk(learner2, 0.0, 0.25, 0.5, 0.2)   # extends the same platform
    t = _fall(learner2, t, 0.5, 0.2, 0.35)
    t = _walk(learner2, t, 0.54, 0.7, 0.35)
    apply_to(learner2, record)
    assert len(record['platforms']) == 2
    top = min(record['platforms'], key=lambda p: p['y'])
    assert top['x_min'] <= 0.11 and top['x_max'] >= 0.49
    assert len(record['links']) == 1
