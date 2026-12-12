"""Shared pytest setup: import the sidecar modules from the parent folder and point
every test at its own throwaway data dir, so the real settings, history and plugins
are never touched. None of these tests import pywebview."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("ANTIGRAVITY_EXECUTABLE_DATA_DIR", str(tmp_path))
    return tmp_path
