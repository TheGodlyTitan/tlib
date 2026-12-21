from __future__ import annotations
from typing import TYPE_CHECKING
from itertools import count
from datetime import (
    timedelta,
    datetime,
    date,
    UTC,
)
import uuid

from database.models import (
    GradingSubmission,
    WishlistEntry,
    PlayerBalance,
    PokedexNumber,
    ExpansionRow,
    BannedPlayer,
    PlayerLevel,
    PlayerPity,
    SeriesRow,
    SetRarity,
    PrintRow,
    CardCopy,
    CardRow,
    SetRow,
    Player,
)
from lib.enums import (
    SeriesCategory,
    SeriesEra,
    ExpansionType,
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    CardRarity,
    CopySource,
    CopyState,
    CopyGrade,
    PrintFlags,
    Currency,
    GradingStatus,
)

if TYPE_CHECKING:
    from typing import Iterator


__all__ = (
    "build_series",
    "build_expansion",
    "build_set",
    "build_rarity",
    "build_card",
    "build_pokedex",
    "build_print",
    "build_player",
    "build_copy",
    "build_level",
    "build_balance",
    "build_pity",
    "build_wish",
    "build_submission",
    "build_ban",
    "reset_sequences",
)

# ── Sequences ─────────────────────────────────────────────────────────────────
#
# Every factory draws its identity from a per-entity counter rather than a
# hardcoded literal. Two calls to the same factory therefore never collide
# on a primary key or a UNIQUE column — which is what lets a test say "give
# me two series" without inventing IDs it doesn't care about.
#
# reset_sequences() is called by an autouse fixture, so IDs restart at 1 for
# every test and failure output stays stable regardless of test order.

_sequences: dict[str, Iterator[int]] = {}


def _next(entity: str) -> int:
    """
    Return the next sequence number for `entity`, starting at 1.
    """
    return next(_sequences.setdefault(entity, count(1)))


def reset_sequences() -> None:
    """
    Restart every entity sequence at 1.
    """
    _sequences.clear()


def _merge(defaults: dict, overrides: dict) -> dict:
    """
    Merge caller overrides over factory defaults.

    None is a meaningful value throughout this schema (a primary print's
    `variant`, an unset `image_url`), so an explicit None override is
    always honoured rather than treated as "not supplied".
    """
    return defaults | overrides


# ── Series ────────────────────────────────────────────────────────────────────

def build_series(**overrides) -> SeriesRow:
    """
    Build an unpersisted SeriesRow.

    Defaults are sequence-derived, so repeated calls produce distinct
    IDs and distinct names — SeriesRow.name is UNIQUE.

    Parameters
    ----------
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `SeriesRow`
        The unpersisted row.
    """
    n = _next("series")
    return SeriesRow(**_merge(
        dict(
            id           = f"tcg_series_{n}",
            name         = f"Series {n}",
            category     = SeriesCategory.OFFICIAL,
            era          = SeriesEra.VINTAGE,
            release_date = date(1999, 1, 9),
            image_url    = None,
            weight       = 1.0,
        ),
        overrides,
    ))


# ── Expansion ─────────────────────────────────────────────────────────────────

def build_expansion(series_id: str, **overrides) -> ExpansionRow:
    """
    Build an unpersisted ExpansionRow.

    Parameters
    ----------
    series_id : `str`
        ID of an already-persisted SeriesRow.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `ExpansionRow`
        The unpersisted row.
    """
    n = _next("expansion")
    return ExpansionRow(**_merge(
        dict(
            id           = f"exp_{n}",
            series_id    = series_id,
            name         = f"Expansion {n}",
            code         = f"E{n}",
            type         = ExpansionType.REGULAR,
            release_date = date(1999, 1, 9),
            weight       = 1.0,
            symbol_url   = None,
            logo_url     = None,
        ),
        overrides,
    ))


# ── Set ───────────────────────────────────────────────────────────────────────

def build_set(expansion_id: str, **overrides) -> SetRow:
    """
    Build an unpersisted SetRow.

    Parameters
    ----------
    expansion_id : `str`
        ID of an already-persisted ExpansionRow.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `SetRow`
        The unpersisted row.
    """
    n = _next("set")
    return SetRow(**_merge(
        dict(
            id            = f"set_{n}",
            expansion_id  = expansion_id,
            name          = f"Set {n}",
            printed_total = "102",
            weight        = 1.0,
            is_subset     = False,
        ),
        overrides,
    ))


# ── Rarity ────────────────────────────────────────────────────────────────────

def build_rarity(set_id: str, **overrides) -> SetRarity:
    """
    Build an unpersisted SetRarity.

    (set_id, rarity) is the composite primary key, so two rarities for
    the same set must differ in `rarity`.

    Parameters
    ----------
    set_id : `str`
        ID of an already-persisted SetRow.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `SetRarity`
        The unpersisted row.
    """
    return SetRarity(**_merge(
        dict(
            set_id = set_id,
            rarity = CardRarity.TCG_COMMON,
            chance = 50.0,
        ),
        overrides,
    ))


# ── Card ──────────────────────────────────────────────────────────────────────

def build_card(set_id: str, **overrides) -> CardRow:
    """
    Build an unpersisted CardRow.

    Parameters
    ----------
    set_id : `str`
        ID of an already-persisted SetRow.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `CardRow`
        The unpersisted row.
    """
    n = _next("card")
    return CardRow(**_merge(
        dict(
            id        = f"card_{n}",
            set_id    = set_id,
            name      = f"Card {n}",
            number    = str(n),
            supertype = CardSupertype.POKEMON,
            subtypes  = CardSubtypes.BASIC,
            energy    = CardEnergy.COLORLESS,
            rarity    = CardRarity.TCG_COMMON,
            weight    = 1.0,
            artist    = "Test Artist",
            image_url = None,
            is_secret = False,
        ),
        overrides,
    ))


# ── Pokedex ───────────────────────────────────────────────────────────────────

def build_pokedex(card_id: str, number: int = 1, **overrides) -> PokedexNumber:
    """
    Build an unpersisted PokedexNumber.

    (card_id, number) is the composite primary key.

    Parameters
    ----------
    card_id : `str`
        ID of an already-persisted CardRow.
    number : `int`
        The Pokedex number. Defaults to 1.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `PokedexNumber`
        The unpersisted row.
    """
    return PokedexNumber(**_merge(
        dict(card_id=card_id, number=number),
        overrides,
    ))


# ── Print ─────────────────────────────────────────────────────────────────────

def build_print(card_id: str, **overrides) -> PrintRow:
    """
    Build an unpersisted PrintRow.

    Defaults to the *primary* print — `id` equals `card_id` and
    `variant` is None, which is how PrintRepository identifies it.

    Passing `variant=` without an explicit `id=` derives a suffixed ID
    (`card_1a`, `card_1b`, ...) so variants never collide with the
    primary print or with each other.

    Parameters
    ----------
    card_id : `str`
        ID of an already-persisted CardRow.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `PrintRow`
        The unpersisted row.
    """
    if overrides.get("variant") is not None and "id" not in overrides:
        suffix = chr(ord("a") + _next(f"print:{card_id}") - 1)
        overrides = overrides | {"id": f"{card_id}{suffix}"}

    return PrintRow(**_merge(
        dict(
            id        = card_id,
            card_id   = card_id,
            variant   = None,
            image_url = None,
            flags     = PrintFlags.NONE,
            chance    = 1.0,
        ),
        overrides,
    ))


# ── Player & Copy ─────────────────────────────────────────────────────────────
#
# Not content models — but a CardCopy is the only row that can hold a
# RESTRICT against a print, so PrintRepository's protected delete path
# cannot be exercised without one. The player-state factories below serve
# the players/ repositories, which own these rows outright.

def build_player(**overrides) -> Player:
    """
    Build an unpersisted Player.

    Parameters
    ----------
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `Player`
        The unpersisted row.
    """
    return Player(**_merge(
        dict(id=1_000_000 + _next("player")),
        overrides,
    ))


def build_copy(
    print_id:  str,
    card_id:   str,
    player_id: int,
    **overrides,
) -> CardCopy:
    """
    Build an unpersisted CardCopy.

    Parameters
    ----------
    print_id : `str`
        ID of an already-persisted PrintRow.
    card_id : `str`
        ID of an already-persisted CardRow.
    player_id : `int`
        ID of an already-persisted Player.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `CardCopy`
        The unpersisted row.
    """
    n = _next("copy")
    return CardCopy(**_merge(
        dict(
            id             = uuid.uuid4(),
            tag            = f"TAG{n:05d}",
            print_id       = print_id,
            card_id        = card_id,
            player_id      = player_id,
            source         = CopySource.DRAWN,
            originator_id  = player_id,
            print_sequence = n,
            state          = CopyState.AVAILABLE,
        ),
        overrides,
    ))


# ── Player State ──────────────────────────────────────────────────────────────
#
# One row per player for levels and pity, one per player per currency for
# balances. Unlike the content chain these carry no sequence-derived
# identity of their own — the player's ID *is* the key — so each takes its
# parent explicitly and there is nothing to make unique.

def build_level(player_id: int, **overrides) -> PlayerLevel:
    """
    Build an unpersisted PlayerLevel.

    `level` is not a column — it is derived from `total_xp` — so a test
    placing a player at a level does it by setting the XP that produces
    one.

    Parameters
    ----------
    player_id : `int`
        ID of an already-persisted Player.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `PlayerLevel`
        The unpersisted row.
    """
    return PlayerLevel(**_merge(
        dict(
            player_id     = player_id,
            total_xp      = 0,
            last_level_up = None,
        ),
        overrides,
    ))


def build_balance(player_id: int, **overrides) -> PlayerBalance:
    """
    Build an unpersisted PlayerBalance.

    (player_id, currency) is the composite primary key, so two balances
    for the same player must differ in `currency`.

    Parameters
    ----------
    player_id : `int`
        ID of an already-persisted Player.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `PlayerBalance`
        The unpersisted row.
    """
    return PlayerBalance(**_merge(
        dict(
            player_id = player_id,
            currency  = Currency.COIN,
            balance   = 0,
        ),
        overrides,
    ))


def build_pity(player_id: int, **overrides) -> PlayerPity:
    """
    Build an unpersisted PlayerPity.

    Parameters
    ----------
    player_id : `int`
        ID of an already-persisted Player.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `PlayerPity`
        The unpersisted row.
    """
    return PlayerPity(**_merge(
        dict(player_id=player_id, count=0),
        overrides,
    ))


def build_wish(
    player_id: int,
    print_id:  str,
    **overrides,
) -> WishlistEntry:
    """
    Build an unpersisted WishlistEntry.

    Takes both halves of the key explicitly, and derives neither. A
    wish is the pairing of a player with a print that both already
    exist, so there is no third value for a sequence to supply.

    Parameters
    ----------
    player_id : `int`
        ID of an already-persisted Player.
    print_id : `str`
        ID of an already-persisted PrintRow.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `WishlistEntry`
        The unpersisted row.
    """
    return WishlistEntry(**_merge(
        dict(player_id=player_id, print_id=print_id),
        overrides,
    ))


def build_ban(player_id: int | None = None, **overrides) -> BannedPlayer:
    """
    Build an unpersisted BannedPlayer.

    Takes a raw ID rather than a persisted Player deliberately:
    `banned_players` has no foreign key to `players`, so a ban can exist
    for an ID that has never registered — and the tests have to be able to
    build that case. That is also why `player_id` is optional here and
    required by every other player-state factory.

    Parameters
    ----------
    player_id : `int` | `None`
        The Discord user ID to ban. Need not exist in `players`. None
        draws a sequence-derived ID, distinct from the range
        `build_player` uses so the two can never collide by accident.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `BannedPlayer`
        The unpersisted row.
    """
    n = _next("ban")
    return BannedPlayer(**_merge(
        dict(
            player_id = player_id if player_id is not None else 2_000_000 + n,
            reason    = f"Reason {n}",
            banned_by = 900_000 + n,
        ),
        overrides,
    ))


def build_submission(
    player_id: int,
    copy_id:   uuid.UUID,
    print_id:  str,
    **overrides,
) -> GradingSubmission:
    """
    Build an unpersisted GradingSubmission.

    Takes all three of the values that identify what was submitted and
    derives none of them: a submission names a player and a copy that
    both already exist, and the print is a denormalised copy of that
    copy's own.

    Defaults to a live submission that has already finished, which is
    the state most reads turn on. Pass `finishes_at=` to put it back in
    the future, or `status=` to resolve it.

    Parameters
    ----------
    player_id : `int`
        ID of an already-persisted Player.
    copy_id : `uuid.UUID`
        ID of an already-persisted CardCopy.
    print_id : `str`
        ID of the print that copy is of.
    **overrides
        Column values to override on the built row.

    Returns
    -------
    `GradingSubmission`
        The unpersisted row.
    """
    sent = datetime.now(UTC) - timedelta(hours=2)
    return GradingSubmission(**_merge(
        dict(
            player_id    = player_id,
            copy_id      = copy_id,
            print_id     = print_id,
            status       = GradingStatus.SUBMITTED,
            grade        = CopyGrade.FINE,
            currency     = Currency.COIN,
            cost         = 500,
            submitted_at = sent,
            finishes_at  = sent + timedelta(hours=1),
        ),
        overrides,
    ))
