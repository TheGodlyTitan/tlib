"""The annotated types that normalise a field the API sends two ways.

`ApiDate` is the model half of a correction storage also makes in SQL.
The API sends both `1999/01/09` and
`1999-01-09` for one field, and `/` sorts after `-`, so a mixed column
puts January after December.

Driven through a `TypeAdapter` rather than through one game's card,
because the alias is the subject and every game annotating a field
with it gets this validator and no other.

Offline, no key.
"""
from __future__ import annotations
from datetime import date

from pydantic import (
    ValidationError,
    TypeAdapter,
)
import pytest

from scrydex.lib import (
    ListOrEmpty,
    ApiDate,
)


RELEASE  = TypeAdapter(ApiDate)
SUBTYPES = TypeAdapter(ListOrEmpty[str])


# ApiDate


@pytest.mark.parametrize("sent", ["1999/01/09", "1999-01-09"])
def test_a_date_arrives_as_a_date_whichever_separator_was_sent(sent):
    """Parse both slash and hyphen separated API dates."""
    assert RELEASE.validate_python(sent) == date(1999, 1, 9)


def test_a_date_that_is_not_a_string_is_passed_through_untouched():
    """Accept an already parsed date."""
    # The validator is a `BeforeValidator` over anything, so the branch
    # that leaves a non-string alone is what lets a `date` already
    # parsed -- a round-tripped model, a hand-built one -- validate.
    assert RELEASE.validate_python(date(1999, 1, 9)) == date(1999, 1, 9)


def test_a_value_that_is_no_date_at_all_is_still_refused():
    """Reject an unparseable date string with a validation error."""
    # Tolerance belongs to the enums, not here: a field the API renamed
    # or re-shaped must fail rather than arrive as something else.
    with pytest.raises(ValidationError):
        RELEASE.validate_python("the ninth of January")


# ListOrEmpty


def test_a_null_list_arrives_as_an_empty_list():
    """Normalize a null list field to an empty list."""
    assert SUBTYPES.validate_python(None) == []


def test_a_populated_list_is_unchanged():
    """Preserve the items of a populated list."""
    assert SUBTYPES.validate_python(["Stage 2"]) == ["Stage 2"]


def test_a_bare_string_is_not_a_list():
    """Reject a bare string in a list field."""
    # Only `StrList` widens a bare string into a one-item list. A plain
    # `ListOrEmpty` normalises the `null` and nothing else.
    with pytest.raises(ValidationError):
        SUBTYPES.validate_python("Stage 2")
