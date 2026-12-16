# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Shared fixtures for review-loop hook tests."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Keep user-level preferences out of tests.

    ``_loop_state`` prefers ``~/.cursor/review-loop/preferences.json`` over the
    project layer. A developer machine that has one would otherwise change the
    outcome of every ``start_loop_state`` test, so point ``HOME`` at an empty
    directory for the duration of each test.
    """
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    yield
