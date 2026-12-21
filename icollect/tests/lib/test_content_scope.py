import pytest

from lib.enums import ContentScope


def test_scopes_sort_by_depth_not_alphabetically() -> None:
    assert ContentScope.SERIES < ContentScope.CARD
    assert sorted(ContentScope.all()) == [
        ContentScope.SERIES,
        ContentScope.EXPANSION,
        ContentScope.SET,
        ContentScope.CARD,
        ContentScope.PRINT,
    ]


def test_parse_accepts_any_casing_and_rejects_a_non_scope() -> None:
    assert ContentScope.parse(" PRINT ") is ContentScope.PRINT
    assert ContentScope.parse(ContentScope.SET) is ContentScope.SET

    with pytest.raises(ValueError):
        ContentScope.parse("variant")


def test_expand_de_duplicates_mixed_values() -> None:
    assert ContentScope.expand(["card", ContentScope.CARD, "series"]) == frozenset(
        {ContentScope.CARD, ContentScope.SERIES}
    )
