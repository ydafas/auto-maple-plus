"""The Classic profile, template registry and scan table must agree with each other."""

import os

import pytest

from src.common import classic, templates
from src.modules import watcher_scan_table


def test_every_registered_template_names_a_known_feature():
    for name, (description, feature) in templates.REGISTRY.items():
        assert description, name
        assert feature is None or feature in classic.FEATURES, (name, feature)


def test_every_scan_is_registered_and_complete():
    required = {'image', 'flag', 'threshold', 'invert', 'feature', 'match'}
    for name, scan in watcher_scan_table.SCANS.items():
        assert required <= set(scan), name
        assert scan['image'] in templates.REGISTRY, (name, scan['image'])
        assert scan['feature'] in classic.FEATURES, (name, scan['feature'])
        assert 0 < scan['match'] <= 1


def test_modern_only_features_default_off():
    for feature in ('runes', 'cash_shop_reset', 'exp_coupon_buffs', 'violetta_minigame',
                    'especia_portal', 'polo_portal', 'second_password_keypad'):
        assert classic.enabled(feature) is False, feature


def test_unknown_feature_raises():
    with pytest.raises(KeyError):
        classic.enabled('not_a_feature')


def test_required_minimap_templates_exist_somewhere():
    for name in ('minimap_tl_template.png', 'minimap_br_template.png', 'player_template.png'):
        assert templates.path_for(name) is not None, name


def test_profile_folder_is_preferred(tmp_path, monkeypatch):
    import cv2
    import numpy as np

    (tmp_path / 'classic').mkdir()
    cv2.imwrite(str(tmp_path / 'thing.png'), np.zeros((4, 4), np.uint8))
    cv2.imwrite(str(tmp_path / 'classic' / 'thing.png'), np.full((6, 6), 255, np.uint8))
    monkeypatch.setattr(templates, 'ASSETS_DIR', str(tmp_path))

    image = templates.load('thing.png')
    assert image.shape == (6, 6)
    assert 'thing.png' not in templates.fallbacks()


def test_fallback_is_reported(tmp_path, monkeypatch):
    import cv2
    import numpy as np

    cv2.imwrite(str(tmp_path / 'old.png'), np.zeros((4, 4), np.uint8))
    monkeypatch.setattr(templates, 'ASSETS_DIR', str(tmp_path))

    assert templates.load('old.png') is not None
    assert templates.fallbacks() == ['old.png']


def test_missing_template(tmp_path, monkeypatch):
    monkeypatch.setattr(templates, 'ASSETS_DIR', str(tmp_path))
    assert templates.load('nope.png') is None
    assert templates.missing() == ['nope.png']
    with pytest.raises(FileNotFoundError):
        templates.load('nope2.png', required=True)
