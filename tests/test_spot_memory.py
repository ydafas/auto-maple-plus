from src.detection.monsters import SpotMemory


def test_spot_is_ignored_after_max_rounds_then_expires():
    spots = SpotMemory(max_rounds=3, ignore_for=10)
    assert not spots.attacked((500, 400), 0)
    assert not spots.attacked((510, 405), 1)        # Same spot, slightly shifted
    assert spots.attacked((495, 398), 2)
    assert spots.is_ignored((505, 402), 3)
    assert not spots.is_ignored((900, 402), 3)      # Elsewhere still counts
    assert not spots.is_ignored((505, 402), 13)     # Expired


def test_clear_forgets_everything():
    spots = SpotMemory(max_rounds=1)
    spots.attacked((100, 100), 0)
    assert spots.is_ignored((100, 100), 1)
    spots.clear()
    assert not spots.is_ignored((100, 100), 1)
