"""Skill profiles: defaults, save/load round trip, and buff/cooldown timing."""

import json

import pytest

from src.common import skill_profile


@pytest.fixture
def profile_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(skill_profile, 'PROFILE_DIR', str(tmp_path))
    return tmp_path


def test_default_magician_profile_is_created(profile_dir):
    profile = skill_profile.load()
    names = [s['name'] for s in profile['skills']]
    assert {'Magic Claw', 'Energy Bolt', 'Magic Guard', 'Magic Armor', 'Teleport'} <= set(names)
    assert (profile_dir / 'classic_magician.json').exists()
    assert profile['potions']['enabled'] is False


def test_round_trip_and_normalize(profile_dir):
    data = {'name': 'Test', 'skills': [{'name': 'Fire Arrow', 'key': 'q', 'type': 'bogus'}],
            'potions': {'enabled': True, 'hp': {'key': 'delete', 'threshold': 40}}}
    skill_profile.save('test', data)
    loaded = skill_profile.load('test')
    skill = loaded['skills'][0]
    assert skill['type'] == 'other'                     # unknown types are coerced
    assert skill['cast_time'] == 0.6                    # missing fields are filled in
    assert loaded['potions']['hp']['key'] == 'delete'
    assert loaded['potions']['hp']['threshold'] == 40
    assert loaded['potions']['mp']['threshold'] == 30   # default kept
    assert json.loads((profile_dir / 'test.json').read_text())['name'] == 'Test'


def test_skill_filters_and_lookup(profile_dir):
    state = skill_profile.SkillState()
    state.activate('classic_magician')
    attacks = state.skills('attack')
    assert [s['name'] for s in attacks] == ['Magic Claw', 'Energy Bolt']
    assert attacks[0]['key'] == 'shift'
    assert state.find('magic claw')['type'] == 'attack'
    assert state.find('Magic Armor') is None                    # disabled until its key is set
    assert state.skills('move') == []                           # Teleport disabled by default
    assert state.ensure()['potions']['hp']['key'] == 'insert'


def test_buff_recast_timing(profile_dir):
    state = skill_profile.SkillState()
    state.activate('classic_magician')
    armor = next(s for s in state.ensure()['skills'] if s['name'] == 'Magic Armor')  # 600 s
    assert state.ready(armor, now=1000)
    state.mark_used(armor, now=1000)
    assert not state.ready(armor, now=1000 + 500)
    assert state.ready(armor, now=1000 + 600 - skill_profile.BUFF_REFRESH_MARGIN)


def test_cooldown_timing(profile_dir):
    state = skill_profile.SkillState()
    state.activate('classic_magician')
    claw = state.find('Magic Claw')
    claw['cooldown'] = 2
    state.mark_used(claw, now=10)
    assert not state.ready(claw, now=11)
    assert state.ready(claw, now=12)
