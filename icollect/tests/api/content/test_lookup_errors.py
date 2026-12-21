"""
The lookup errors: where they sit in the tree, and what they carry to
the embed that renders them.

`bot/embeds/resolver.py` matches on the base and reads `label`,
`entity_id` and `in_database` off whichever leaf arrived, so all three
are contract rather than convenience.
"""
from __future__ import annotations

import pytest

from errors import iCollectException

from api.content import (
    ExpansionNotFoundError,
    CategoryNotFoundError,
    ContentNotFoundError,
    SeriesNotFoundError,
    CardNotFoundError,
    ContentError,
)


LEAVES = (
    CategoryNotFoundError,
    SeriesNotFoundError,
    ExpansionNotFoundError,
    CardNotFoundError,
)


# ── The Tree ──────────────────────────────────────────────────────────────────

def test_a_lookup_miss_is_caught_by_the_application_handler() -> None:
    assert issubclass(ContentNotFoundError, iCollectException)


def test_a_lookup_miss_is_not_a_validation_failure() -> None:
    """
    `ContentError` inherits `ValueError` so that a pipeline failure
    raised inside a Pydantic validator is wrapped rather than escaping.
    A lookup that matched nothing is not that, so it hangs off
    `iCollectException` beside `ContentError` instead of under it.
    """
    assert not issubclass(ContentNotFoundError, ValueError)
    assert not issubclass(ContentNotFoundError, ContentError)


@pytest.mark.parametrize("leaf", LEAVES)
def test_every_leaf_descends_from_the_lookup_base(
    leaf: type[ContentNotFoundError],
) -> None:
    assert issubclass(leaf, ContentNotFoundError)


# ── What The Embed Reads ──────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("leaf", "label"),
    [
        (CategoryNotFoundError,  "Category"),
        (SeriesNotFoundError,    "Series"),
        (ExpansionNotFoundError, "Expansion"),
        (CardNotFoundError,      "Card"),
    ],
    ids = ["category", "series", "expansion", "card"],
)
def test_every_leaf_names_its_own_entity_type(
    leaf:  type[ContentNotFoundError],
    label: str,
) -> None:
    assert leaf.label              == label
    assert leaf("e_missing").label == label


def test_the_lookup_base_labels_an_entity_it_cannot_name() -> None:
    assert ContentNotFoundError.label == "Item"


@pytest.mark.parametrize("leaf", LEAVES)
def test_a_miss_reports_nothing_in_the_database_by_default(
    leaf: type[ContentNotFoundError],
) -> None:
    error = leaf("e_missing")

    assert error.entity_id   == "e_missing"
    assert error.in_database is False


@pytest.mark.parametrize("leaf", LEAVES)
def test_a_stale_catalog_is_carried_through_to_the_embed(
    leaf: type[ContentNotFoundError],
) -> None:
    error = leaf("e_missing", in_database=True)

    assert error.entity_id   == "e_missing"
    assert error.in_database is True
