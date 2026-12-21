from __future__ import annotations

import pytest
from pydantic import ValidationError

from .conftest import build_config


# ── The Memory Bound ──────────────────────────────────────────────────────────

def test_a_bound_below_one_batch_is_refused() -> None:
    """
    Both fields pass their own constraints, and the pair is still wrong.

    A bound below the batch size would drop entries while a flush was
    still assembling the batch meant to save them.
    """
    with pytest.raises(ValidationError):
        build_config(max_batch=5_000, max_entries=100)


def test_a_bound_equal_to_one_batch_is_allowed() -> None:
    config = build_config(max_batch=100, max_entries=100)

    assert config.max_entries == 100


# ── Intervals ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("flush_seconds", [0, -1], ids=["zero", "negative"])
def test_an_interval_of_zero_or_less_is_refused(flush_seconds: float) -> None:
    # A zero interval is a loop that never waits, not a loop that
    # writes immediately.
    with pytest.raises(ValidationError):
        build_config(flush_seconds=flush_seconds)
