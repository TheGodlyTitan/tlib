"""Every client gives a type checker its own game's models."""
from __future__ import annotations
from pathlib import Path

import pytest


ROOT = Path(__file__).parents[3]


def test_every_client_is_typed_by_its_game(monkeypatch: pytest.MonkeyPatch):
    mypy = pytest.importorskip("mypy.api")
    monkeypatch.chdir(ROOT)
    monkeypatch.setenv("MYPYPATH", "src")
    report, errors, status = mypy.run([
        # Not the project's settings: they let a missing import be `Any`,
        # and every type here would then agree with every other.
        "--config-file=",
        "--strict",
        "--follow-imports=silent",
        "--cache-dir=.mypy_cache/typing",
        "tests/typing/clients.py",
    ])
    assert (report, errors, status) == (
        "Success: no issues found in 1 source file\n", "", 0,
    )
