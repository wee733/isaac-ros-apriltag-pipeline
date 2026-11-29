"""Helpers for loading detector modules from the source checkout."""
import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parent


@pytest.fixture
def load_module(monkeypatch):
    def load(path):
        monkeypatch.syspath_prepend(str(path.parent))
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    return load
