"""Price fixtures with distinct optional fields.

Page walks include a daily trend, stored rows have an empty trend mapping,
and event prices omit trends by default.
"""
from __future__ import annotations


__all__ = (
    "EVENT_PRICE",
    "POP_REPORT",
    "ROW_GRADED_PRICE",
    "ROW_RAW_PRICE",
    "WALK_GRADED_PRICE",
    "WALK_RAW_PRICE",
)


WALK_RAW_PRICE    = {
    "condition": "NM", "grade": None, "company": None,
    "is_perfect": False, "is_signed": False, "is_error": False,
    "type": "raw",
    "low": 1000, "mid": None, "high": 1000, "market": 1000,
    "currency": "USD", "source_currency": "USD",
    "trends": {"days_1": {"price_change": 0, "percent_change": 0}},
}
WALK_GRADED_PRICE = {
    "condition": None, "grade": "10", "company": "PSA",
    "is_perfect": False, "is_signed": False, "is_error": False,
    "type": "graded",
    "low": 270100, "mid": 487250, "high": 1385274, "market": 890279.26,
    "currency": "USD", "source_currency": "USD",
    "trends": {"days_1": {"price_change": 0, "percent_change": 0}},
}

ROW_PRICE        = {
    "condition": None, "grade": None, "company": None,
    "is_perfect": False, "is_signed": False, "is_error": False,
    "low": 1000, "mid": None, "high": 1000, "market": 1000,
    "currency": "USD", "source_currency": "USD", "trends": {},
}
ROW_RAW_PRICE    = {**ROW_PRICE, "type": "raw", "condition": "NM"}
ROW_GRADED_PRICE = {**ROW_PRICE, "type": "graded", "grade": "10", "company": "PSA"}

POP_REPORT = {
    "company": "PSA", "total": 12, "grade_total": 10,
    "qualified_grade_total": 1, "half_grade_total": 1,
    "grades": [{"grade": "10", "count": 10}], "external_id": "x-1",
}


def EVENT_PRICE(type: str, **overrides) -> dict:
    """Build an event price with the supplied field overrides."""
    return {
        "condition":       "NM" if type == "raw" else None,
        "grade":           None if type == "raw" else "10",
        "company":         None if type == "raw" else "PSA",
        "is_perfect":      False,
        "is_signed":       False,
        "is_error":        False,
        "type":            type,
        "low":             1.0,
        "mid":             2.0,
        "high":            3.0,
        "market":          2.5,
        "currency":        "USD",
        "source_currency": "USD",
        **overrides,
    }
