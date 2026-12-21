from datetime import date

from lib.enums import SeriesEra


def test_a_release_before_the_ex_era_is_vintage() -> None:
    assert SeriesEra.from_release_date(date(2002, 9, 15)) is SeriesEra.VINTAGE


def test_a_release_from_ex_up_to_black_and_white_is_classic() -> None:
    assert SeriesEra.from_release_date(date(2003, 7, 18)) is SeriesEra.CLASSIC
    assert SeriesEra.from_release_date(date(2010, 2, 10)) is SeriesEra.CLASSIC


def test_a_release_from_black_and_white_onwards_is_modern() -> None:
    assert SeriesEra.from_release_date(date(2011, 4, 25)) is SeriesEra.MODERN
    assert SeriesEra.from_release_date(date(2025, 9, 26)) is SeriesEra.MODERN
