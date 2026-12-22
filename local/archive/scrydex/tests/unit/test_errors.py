"""The hierarchy in docs/reference/errors.md, asserted against the module.

The expected shape is written out here rather than derived, so a class that
silently changes parent fails instead of agreeing with itself.
"""

from __future__ import annotations

import pytest

from scrydex_v1 import errors

# name -> its specified parent, per errors.md "Hierarchy".
HIERARCHY = {
    "ScrydexError": Exception,
    "APIError": "ScrydexError",
    "AuthenticationError": "APIError",
    "AuthorizationError": "APIError",
    "NotFoundError": "APIError",
    "RateLimitError": "APIError",
    "CreditCapError": "APIError",
    "ServerError": "APIError",
    "PaginationError": "APIError",
    "HTTPError": "ScrydexError",
    "TimeoutError": "HTTPError",
    "CacheError": "ScrydexError",
    "ModelError": "ScrydexError",
    "ModelValidationError": "ModelError",
    "UsageError": "ScrydexError",
    "UsageLimitError": "UsageError",
    "FeatureUnavailableError": "UsageError",
    "ConfigError": "ScrydexError",
}

# name -> the attributes errors.md "Where each comes from" assigns it.
ATTRIBUTES = {
    "APIError": {"status_code": 404},
    "HTTPError": {"cause": OSError("boom")},
    "TimeoutError": {"cause": OSError("boom")},
    "CacheError": {"operation": "read"},
    "ModelValidationError": {
        "raw_data": {"id": "sv1-1"},
        "validation_error": ValueError("bad"),
        "model": dict,
    },
    "UsageLimitError": {"limit": 5000, "consumed": 4999, "available": 1, "cost": 3},
    "FeatureUnavailableError": {
        "feature": "price_history",
        "plan": "starter",
        "required_plan": "growth",
    },
    "ConfigError": {"field": "short_ttl"},
    "CreditCapError": {"status_code": 403},
}


@pytest.mark.parametrize("name", sorted(HIERARCHY))
def test_exception_exists(name: str) -> None:
    assert hasattr(errors, name), f"{name} is specified in errors.md and does not exist"


@pytest.mark.parametrize("name", sorted(HIERARCHY))
def test_parent_is_the_specified_one(name: str) -> None:
    expected = HIERARCHY[name]
    if isinstance(expected, str):
        expected = getattr(errors, expected)
    assert getattr(errors, name).__bases__ == (expected,)


@pytest.mark.parametrize("name", sorted(set(HIERARCHY) - {"ScrydexError"}))
def test_everything_descends_from_the_root(name: str) -> None:
    assert issubclass(getattr(errors, name), errors.ScrydexError)


def test_all_lists_the_whole_hierarchy() -> None:
    assert set(errors.__all__) == set(HIERARCHY)


@pytest.mark.parametrize("name", sorted(ATTRIBUTES))
def test_carries_its_attributes(name: str) -> None:
    kwargs = ATTRIBUTES[name]
    exc = getattr(errors, name)("something failed", **kwargs)
    assert str(exc) == "something failed"
    for attribute, value in kwargs.items():
        assert getattr(exc, attribute) == value


def test_api_subclasses_inherit_status_code() -> None:
    for name in (
        "AuthenticationError",
        "NotFoundError",
        "ServerError",
        "PaginationError",
    ):
        assert getattr(errors, name)("x", status_code=500).status_code == 500


def test_module_imports_nothing_from_the_project() -> None:
    """errors.py is the one module any stratum may raise from, so it depends on none."""
    foreign = {
        name: value.__module__
        for name, value in vars(errors).items()
        if isinstance(value, type)
        and value.__module__.startswith("scrydex")
        and value.__module__ != "scrydex.errors"
    }
    assert not foreign, foreign
