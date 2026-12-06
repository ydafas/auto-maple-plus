"""The bundled Classic command book loads and exposes what Auto Maple requires."""

import importlib
import inspect

from src.routine import components


def test_classic_explorer_book():
    book = importlib.import_module('resources.command_books.classic_explorer')
    assert hasattr(book, 'Key')
    assert inspect.isfunction(book.step)
    for name in ('Buff', 'Adjust', 'Attack', 'Skill', 'Jump'):
        cls = getattr(book, name)
        assert issubclass(cls, components.Command), name
    keys = {k for k in vars(book.Key) if not k.startswith('__')}
    assert {'JUMP', 'ATTACK', 'MOVE_SKILL', 'BUFF_1'} <= keys


def test_classic_profile_book():
    book = importlib.import_module('resources.command_books.classic_profile')
    assert hasattr(book, 'Key') and hasattr(book.Key, 'JUMP')
    assert inspect.isfunction(book.step)
    for name in ('Buff', 'Adjust', 'Attack', 'Skill', 'Jump'):
        assert issubclass(getattr(book, name), components.Command), name
