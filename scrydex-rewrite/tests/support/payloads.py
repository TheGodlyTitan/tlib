"""Recorded responses with reproducible timestamps for stored records."""
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
import json


__all__ = (
    "FETCHED_AT",
    "payload",
    "stamped",
)


FETCHED_AT = "2026-01-02T03:04:05+00:00"

PAYLOADS = Path(__file__).parent / "payloads"


def payload(name: str) -> dict:
    """Load a fresh copy of a recorded response without its envelope.

    Parameters
    ----------
    name : `str`
        Path relative to the payload directory without the ``.json`` suffix.
    """
    return json.loads((PAYLOADS / f"{name}.json").read_text(encoding="utf-8"))


def stamped(record: dict, **overrides) -> dict:
    """Copy the record and stamp it and any embedded expansion.

    Overrides apply after the record receives `FETCHED_AT`. The embedded
    expansion always receives `FETCHED_AT`, even when supplied as an override.
    """
    out = {**deepcopy(record), "fetched_at": FETCHED_AT, **overrides}
    if "expansion" in out:
        out["expansion"] = {**out["expansion"], "fetched_at": FETCHED_AT}
    return out
