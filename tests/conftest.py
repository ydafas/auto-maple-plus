"""Shared test setup: run from the repo root so relative asset paths resolve."""

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


@pytest.fixture(autouse=True)
def repo_root(monkeypatch):
    monkeypatch.chdir(ROOT)
    from src.common import templates
    templates.clear_cache()
    yield
    templates.clear_cache()
