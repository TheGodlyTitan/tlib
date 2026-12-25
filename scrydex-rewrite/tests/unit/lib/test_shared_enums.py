"""The enums every game shares, put through what they promise.

Game fixtures cover the shared enums incidentally. `ImageType`
and `Marketplace` ride in on a recorded card's `images` and
`marketplaces`, the price enums on the price fixtures, `TrendPeriod` on
one trend key. The lines run. The behaviour -- a grade the SDK has not
catalogued, a currency it has not heard of, a value belonging to the
enum next door -- had no test.

One table, four assertions, eleven enums -- eleven rather than the ten
modules, because `language.py` holds `Language` and `LanguageCode` and
both are bound in `scrydex.lib`. The table uses the catalogue's spelling.
A member renamed or a value edited in `lib/` breaks a row here
rather than a card in one game.

`GradeValue` is the one that is not a row. It declares its own
`_missing_` and answers `None` from it rather than chaining to
`ScrydexEnum`'s, so an uncatalogued grade is *not* admitted as a
member: `GradeValue("ZZZ")` raises, and through a model the value
degrades to the raw `str` the base class keeps only past its member
bound. That is asserted as what the code does, in its own section, and
it is a divergence worth a decision -- see the report.

The unknown values are sentinels unique per enum *and* per test,
because both pieces of state the tolerance keeps are process-wide: the
member is interned on first sight, and the log line is deduplicated per
distinct value for the life of the process.

Offline, no key.
"""
from __future__ import annotations
import logging

from pydantic import create_model
import pytest

from scrydex.lib import (
    GradingCompany,
    CardCondition,
    CurrencyCode,
    LanguageCode,
    TrendPeriod,
    Marketplace,
    GradeValue,
    ImageType,
    ImageSize,
    PriceType,
    Language,
)


# Each row holds a member, the string the API sends for it,
# and a member of a sibling enum. The sent value is written out rather
# than read off the member, so a value edited in `lib/` breaks a
# row here -- read off the member the assertion would be a tautology.
# The sibling pairs are the ones that could plausibly collide: the two
# language enums share every member *name*, and the price enums all
# travel in the same price object.
CASES = (
    (CardCondition.NEAR_MINT,   "NM",           GradeValue.GRADE_10),
    (CurrencyCode.USD,          "USD",          CardCondition.NEAR_MINT),
    (GradeValue.GRADE_9_5,       "9.5",          CurrencyCode.USD),
    (GradingCompany.PSA,        "PSA",          CardCondition.NEAR_MINT),
    (ImageType.FRONT,           "front",        PriceType.RAW),
    (ImageSize.SMALL,           "small",        ImageType.FRONT),
    (Language.ENGLISH,          "English",      LanguageCode.ENGLISH),
    (LanguageCode.ENGLISH,      "EN",           Language.ENGLISH),
    (Marketplace.TCG_PLAYER,    "tcgplayer",    PriceType.RAW),
    (PriceType.RAW,             "raw",          ImageType.FRONT),
    (TrendPeriod.ONE_WEEK,      "days_7",       PriceType.RAW),
)

IDS        = [type(member).__name__ for member, _, _ in CASES]
CATALOGUED = [(member, sent) for member, sent, _ in CASES]

# The ten that inherit `ScrydexEnum._missing_` unaltered.
TOLERANT = [
    (member, sibling) for member, _, sibling in CASES
    if type(member) is not GradeValue
]
TOLERANT_MEMBERS = [member for member, _ in TOLERANT]
TOLERANT_IDS     = [type(member).__name__ for member in TOLERANT_MEMBERS]


def field_of(enum):
    """A one-field model annotated with `enum`.

    The log line is written by the enum's pydantic validator, which
    reads the owning model's name and the field's -- so an unknown
    value reaches it through a model and not through `enum(value)`.
    """
    return create_model(f"{enum.__name__}Holder", value=(enum, ...))


# The catalogue


@pytest.mark.parametrize("member, sent", CATALOGUED, ids=IDS)
def test_a_catalogued_value_resolves_to_its_member(member, sent):
    """Resolve catalogued inputs to known members by identity."""
    enum = type(member)

    assert enum(sent) is member
    assert not member.unknown


# An unknown value


@pytest.mark.parametrize("member", TOLERANT_MEMBERS, ids=TOLERANT_IDS)
def test_an_unknown_value_becomes_a_member_of_the_enum(member):
    """Preserve uncatalogued strings as unknown enum members."""
    enum = type(member)
    sent = f"unknown_{enum.__name__}_becomes_a_member"

    admitted = field_of(enum).model_validate({"value": sent}).value

    assert isinstance(admitted, enum)
    assert admitted == sent
    assert admitted.unknown
    assert sent not in enum.__members__


@pytest.mark.parametrize("member", TOLERANT_MEMBERS, ids=TOLERANT_IDS)
def test_an_unknown_value_is_logged_once(member, caplog):
    """Warn once per unknown string and identify its enum."""
    enum   = type(member)
    sent   = f"unknown_{enum.__name__}_is_logged_once"
    holder = field_of(enum)

    with caplog.at_level(logging.WARNING, logger="scrydex.lib.enums"):
        for _ in range(3):
            holder.model_validate({"value": sent})

    assert len(caplog.records) == 1
    assert sent in caplog.text
    assert enum.__name__ in caplog.text


@pytest.mark.parametrize("member, sibling", TOLERANT, ids=TOLERANT_IDS)
def test_a_sibling_enums_value_does_not_cross(member, sibling):
    """Treat a string catalogued only by a sibling enum as unknown."""
    enum = type(member)

    admitted = enum(sibling.value)

    # Tolerated, like any other uncatalogued string -- but tolerated as
    # unknown. A value this enum does not catalogue must never answer
    # as one of its members just because the enum next door has it.
    assert admitted.unknown, (
        f"{sibling.value!r} resolved as a catalogued "
        f"{enum.__name__}, and belongs to {type(sibling).__name__}"
    )
    assert admitted is not member


# GradeValue, which refuses rather than admits


@pytest.mark.parametrize("sent", ["auth", "AUTHENTIC", "Authentic"])
def test_every_spelling_of_authentic_resolves_to_the_one_member(sent):
    """Resolve authentic grade abbreviations and case variants."""
    # The reason `GradeValue._missing_` exists: the API abbreviates the
    # one non-numeric grade, and cases it three ways.
    assert GradeValue(sent) is GradeValue.AUTHENTIC


def test_an_unknown_grade_is_refused_rather_than_admitted():
    """Raise ValueError for unrecognized grade strings."""
    # `GradeValue._missing_` answers `None` for anything but those
    # spellings, which is `StrEnum`'s refusal and not the base class's
    # tolerance. A sibling enum's value is refused the same way.
    with pytest.raises(ValueError):
        GradeValue("unknown_GradeValue_is_refused")

    with pytest.raises(ValueError):
        sent = CurrencyCode.USD.value
        GradeValue(sent)


def test_an_unknown_grade_degrades_to_a_raw_string_and_is_logged(caplog):
    """Keep an unrecognized model grade as a raw string and warn."""
    sent   = "unknown_GradeValue_degrades"
    holder = field_of(GradeValue)

    with caplog.at_level(logging.WARNING, logger="scrydex.lib.enums"):
        kept = holder.model_validate({"value": sent}).value

    # The refusal reaches pydantic as a `ValidationError`, which the
    # enum's wrap validator answers by keeping the string -- so a graded
    # price carrying a grade the SDK has not catalogued still validates,
    # but its `grade` is a `str` and not a `GradeValue`.
    assert kept == sent
    assert not isinstance(kept, GradeValue)
    assert sent not in GradeValue._value2member_map_
    assert len(caplog.records) == 1
