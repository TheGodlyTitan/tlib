"""
`CardQuery` as a value: what it renders, and what it refuses to drop.

No session here, so the tier hook puts these in `unit` rather than
`integration`, and rightly: a dataclass rendering keywords and display
lines reaches no database, and asking for one to buy the marker would
make the tier lie about what the test costs. What the keywords mean
once `Catalog.find_cards` has them is the subject of `test_find.py`.
"""
from __future__ import annotations

from api.content import CardQuery
from lib.enums import (
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    CardRarity,
)


# ── Emptiness ─────────────────────────────────────────────────────────────────

def test_a_query_with_no_filters_is_empty() -> None:
    assert CardQuery().is_empty is True
    assert CardQuery().as_filters() == {}
    assert CardQuery().describe() == []


def test_one_filter_is_enough_to_stop_being_empty() -> None:
    assert CardQuery(pokedex=25).is_empty is False


def test_narrowing_returns_a_copy_and_leaves_the_original_alone() -> None:
    """
    The pager narrows a query per screen, so a `narrowed` that mutated
    in place would make going back a page impossible.
    """
    original = CardQuery(name="Pikachu")
    narrowed = original.narrowed(rarity=CardRarity.TCG_RARE)

    assert narrowed is not original
    assert original.rarity is None
    assert narrowed.name == "Pikachu"
    assert narrowed.rarity is CardRarity.TCG_RARE


def test_narrowing_to_none_clears_a_filter() -> None:
    cleared = CardQuery(name="Pikachu", pokedex=25).narrowed(name=None)

    assert cleared.as_filters() == {"pokedex": 25}


# ── Rendering Filters ─────────────────────────────────────────────────────────

def test_only_the_filters_that_are_set_reach_the_snapshot() -> None:
    """
    An unset filter has to be absent rather than passed as None:
    `Catalog.find_cards` reads None as "not filtered" too, but a key
    spelled wrong only raises once something actually sends it.
    """
    query = CardQuery(name="Pikachu", artist="Atsuko")

    assert query.as_filters() == {"name": "Pikachu", "artist": "Atsuko"}


def test_a_false_secret_filter_survives_the_render() -> None:
    """
    `secret=False` means "ordinary cards only", which is a filter. A
    render that dropped falsey values alongside None would turn it into
    no filter at all and quietly return the secret rares too.
    """
    assert CardQuery(secret=False).as_filters() == {"is_secret": False}
    assert CardQuery(secret=True).as_filters() == {"is_secret": True}


def test_the_secret_field_renders_under_the_snapshots_spelling() -> None:
    """
    The field is `secret` and the keyword is `is_secret`, which is the
    one place the two names differ. A rename on either side alone
    reaches `Catalog.find_cards` as an unexpected keyword.
    """
    assert "secret" not in CardQuery(secret=True).as_filters()


def test_every_field_renders_under_its_own_keyword() -> None:
    """
    One missing key is one filter the user set and the results ignore,
    with nothing on screen to say so, so the whole set is asserted at
    once rather than a representative few.
    """
    query = CardQuery(
        name         = "Pikachu",
        artist       = "Atsuko",
        rarity       = CardRarity.TCG_COMMON,
        supertype    = CardSupertype.POKEMON,
        energy       = CardEnergy.LIGHTNING,
        subtypes     = CardSubtypes.BASIC,
        pokedex      = 25,
        secret       = False,
        series_id    = "tcg_series_1",
        expansion_id = "exp_1",
        set_id       = "set_1",
    )

    assert set(query.as_filters()) == {
        "name", "artist", "rarity", "supertype", "energy", "subtypes",
        "pokedex", "is_secret", "series_id", "expansion_id", "set_id",
    }


# ── Describing ────────────────────────────────────────────────────────────────

def test_describe_lists_only_the_active_filters() -> None:
    lines = CardQuery(name="Pikachu", pokedex=25).describe()

    assert lines == ["Name: `Pikachu`", "Pokédex: `#25`"]


def test_describe_keeps_one_order_regardless_of_how_it_was_built() -> None:
    """
    The order is the panel's row order, so two users who picked the
    same filters in a different order see the same summary.
    """
    forwards  = CardQuery(name="Pikachu", artist="Atsuko", pokedex=25)
    backwards = CardQuery(pokedex=25, artist="Atsuko", name="Pikachu")

    assert forwards.describe() == backwards.describe()
    assert forwards.describe() == [
        "Name: `Pikachu`",
        "Artist: `Atsuko`",
        "Pokédex: `#25`",
    ]


def test_describe_names_an_enum_by_its_label_not_its_value() -> None:
    lines = CardQuery(
        rarity    = CardRarity.TCG_RARE_HOLO,
        supertype = CardSupertype.POKEMON,
    ).describe()

    assert lines == ["Rarity: `Rare Holo`", "Supertype: `Pokémon`"]


def test_describe_spells_out_every_member_of_a_bitmask() -> None:
    """
    A bitmask filter matches cards sharing any of its members, so a
    summary naming only one of them describes a narrower search than
    the one that ran.
    """
    lines = CardQuery(
        energy   = CardEnergy.FIRE | CardEnergy.WATER,
        subtypes = CardSubtypes.BASIC | CardSubtypes.EX,
    ).describe()

    assert lines == ["Energy: `Fire`, `Water`", "Subtype: `Basic`, `ex`"]


def test_describe_distinguishes_the_two_secret_states() -> None:
    assert CardQuery(secret=True).describe()  == ["Secrets: `Only`"]
    assert CardQuery(secret=False).describe() == ["Secrets: `Excluded`"]


def test_describe_names_each_level_of_the_hierarchy_separately() -> None:
    lines = CardQuery(
        series_id    = "tcg_series_1",
        expansion_id = "exp_1",
        set_id       = "set_1",
    ).describe()

    assert lines == [
        "Series: `tcg_series_1`",
        "Expansion: `exp_1`",
        "Set: `set_1`",
    ]
