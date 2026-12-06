import sys
import types

from src.common import skill_profile


def _potions():
    sys.modules.setdefault('interception', types.ModuleType('interception'))
    from src.modules.potions import Potions
    return Potions()


def test_due_rules():
    p = _potions()
    rules = skill_profile.default_potions()
    rules['hp'].update(key='delete', threshold=50, cooldown=1)
    rules['mp'].update(key='end', threshold=30, cooldown=1)

    assert p.due(rules, 0.40, 0.80, now=100) == ['hp']
    assert p.due(rules, 0.90, 0.20, now=100) == ['mp']
    assert p.due(rules, None, None, now=100) == []

    p.last_drink['hp'] = 99.5          # still on cooldown
    assert p.due(rules, 0.10, 0.90, now=100) == []
    assert p.due(rules, 0.10, 0.90, now=100.6) == ['hp']


def test_no_key_means_no_potion():
    p = _potions()
    rules = skill_profile.default_potions()
    assert p.due(rules, 0.01, 0.01, now=100) == []
