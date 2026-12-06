"""Pure helpers in src/modules/automation.py (pyautogui is stubbed out)."""

import sys
import types

import pytest


@pytest.fixture
def automation(monkeypatch):
    pytest.importorskip('tkinter')
    monkeypatch.setitem(sys.modules, 'pyautogui', types.ModuleType('pyautogui'))
    sys.modules.pop('src.modules.automation', None)
    import src.modules.automation as module
    return module


def test_world_setting(automation):
    assert automation.world_down_presses('3') == 3
    assert automation.world_down_presses(' 0 ') == 0
    assert automation.world_down_presses('Aquila') == 4      # legacy name
    assert automation.world_down_presses('garbage') == 0


def test_channel_moves(automation):
    assert automation.channel_moves(1) == (0, 0)
    assert automation.channel_moves(5) == (0, 4)
    assert automation.channel_moves(6) == (1, 0)
    assert automation.channel_moves(20) == (3, 4)
