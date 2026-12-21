from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from sqlalchemy.exc import IntegrityError

if TYPE_CHECKING:
    from database.repositories.players import WishlistRepository
    from database.repositories.content import (
        PrintRepository,
        PlayerRepository,
    )


def _print_ids(rows) -> list[str]:
    """
    The `print_id` of every row, in the order returned.

    A wish has no `id`, so `helpers.ids` cannot read it, and ordering
    is half of what `get_wishes` promises — a set would throw it away.
    """
    return [row.print_id for row in rows]


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_wishlist_declares_the_expected_tiers(
    wishlist_repo: WishlistRepository,
) -> None:
    assert wishlist_repo.PLAYER_KEY == "player_id"
    assert wishlist_repo._primary_key == ["player_id", "print_id"]
    assert wishlist_repo.ORDER_BY == ("created_at", "print_id")
    assert not hasattr(wishlist_repo, "soft_delete")


# ── The Composite Key ─────────────────────────────────────────────────────────

async def test_several_prints_of_one_card_are_several_rows(
    wishlist_repo: WishlistRepository,
    make_print,
    make_wish,
    player,
    card,
) -> None:
    # The whole point of answer 1: a wish names a print, so wanting the
    # holo and the first edition of one card is two rows, not a
    # conflict.
    holo  = await make_print(card_id=card.id, variant="Holofoil")
    first = await make_print(card_id=card.id, variant="1st Edition")

    await make_wish(print_id=holo.id)
    await make_wish(print_id=first.id)

    wishes = await wishlist_repo.get_wishes(player.id)

    assert _print_ids(wishes) == sorted([holo.id, first.id])


async def test_the_same_print_twice_violates_the_key(
    make_wish,
    print_,
) -> None:
    await make_wish(print_id=print_.id)

    with pytest.raises(IntegrityError):
        await make_wish(print_id=print_.id)


# ── Retrieve ──────────────────────────────────────────────────────────────────

async def test_get_wishes_is_empty_for_a_player_with_none(
    wishlist_repo: WishlistRepository,
    player,
) -> None:
    assert await wishlist_repo.get_wishes(player.id) == []


async def test_get_wishes_returns_only_that_players_rows(
    wishlist_repo: WishlistRepository,
    make_player,
    make_wish,
    player,
    print_,
) -> None:
    stranger = await make_player()
    await make_wish(player_id=player.id, print_id=print_.id)
    await make_wish(player_id=stranger.id, print_id=print_.id)

    wishes = await wishlist_repo.get_wishes(player.id)

    assert [row.player_id for row in wishes] == [player.id]


async def test_get_wishes_breaks_a_timestamp_tie_on_print_id(
    wishlist_repo: WishlistRepository,
    make_print,
    make_wish,
    player,
    card,
) -> None:
    """
    Rows written in one instant come back in a stable order.

    `created_at` is a server default, so a single reconcile writes
    every row with the same timestamp. Ordering on it alone would let
    the page reshuffle between two renders of an unchanged wishlist,
    which is why `print_id` is the second key.
    """
    third  = await make_print(card_id=card.id, variant="C")
    first  = await make_print(card_id=card.id, variant="A")
    second = await make_print(card_id=card.id, variant="B")

    for row in (third, first, second):
        await make_wish(print_id=row.id)

    wishes = await wishlist_repo.get_wishes(player.id)

    assert _print_ids(wishes) == sorted([third.id, first.id, second.id])


# ── Reconcile ─────────────────────────────────────────────────────────────────

async def test_set_card_wishes_inserts_the_chosen_prints(
    wishlist_repo: WishlistRepository,
    make_print,
    player,
    card,
) -> None:
    holo  = await make_print(card_id=card.id, variant="Holofoil")
    plain = await make_print(card_id=card.id)

    await wishlist_repo.set_card_wishes(
        player.id,
        [holo.id, plain.id],
        [holo.id],
    )

    wishes = await wishlist_repo.get_wishes(player.id)

    assert _print_ids(wishes) == [holo.id]


async def test_set_card_wishes_drops_a_print_left_unchosen(
    wishlist_repo: WishlistRepository,
    make_print,
    make_wish,
    player,
    print_,
    card,
) -> None:
    holo = await make_print(card_id=card.id, variant="Holofoil")
    await make_wish(print_id=holo.id)
    await make_wish(print_id=print_.id)

    await wishlist_repo.set_card_wishes(
        player.id,
        [holo.id, print_.id],
        [print_.id],
    )

    wishes = await wishlist_repo.get_wishes(player.id)

    assert _print_ids(wishes) == [print_.id]


async def test_set_card_wishes_with_nothing_chosen_clears_the_card(
    wishlist_repo: WishlistRepository,
    make_print,
    make_wish,
    player,
    print_,
    card,
) -> None:
    holo = await make_print(card_id=card.id, variant="Holofoil")
    await make_wish(print_id=holo.id)
    await make_wish(print_id=print_.id)

    await wishlist_repo.set_card_wishes(player.id, [holo.id, print_.id], [])

    assert await wishlist_repo.get_wishes(player.id) == []


async def test_set_card_wishes_leaves_another_card_alone(
    wishlist_repo: WishlistRepository,
    make_print,
    make_card,
    make_wish,
    player,
    print_,
) -> None:
    other_card  = await make_card()
    other_print = await make_print(card_id=other_card.id)
    await make_wish(print_id=print_.id)
    await make_wish(print_id=other_print.id)

    await wishlist_repo.set_card_wishes(player.id, [other_print.id], [])

    wishes = await wishlist_repo.get_wishes(player.id)

    assert _print_ids(wishes) == [print_.id]


async def test_set_card_wishes_leaves_another_player_alone(
    wishlist_repo: WishlistRepository,
    make_player,
    make_wish,
    player,
    print_,
) -> None:
    stranger = await make_player()
    await make_wish(player_id=stranger.id, print_id=print_.id)

    await wishlist_repo.set_card_wishes(player.id, [print_.id], [])

    assert await wishlist_repo.count_for(stranger.id) == 1


async def test_set_card_wishes_is_idempotent(
    wishlist_repo: WishlistRepository,
    make_print,
    player,
    card,
) -> None:
    # The delete runs before the insert, so a print in both the
    # reconciled set and the chosen set is rewritten rather than
    # colliding with the row already there.
    holo = await make_print(card_id=card.id, variant="Holofoil")

    await wishlist_repo.set_card_wishes(player.id, [holo.id], [holo.id])
    await wishlist_repo.set_card_wishes(player.id, [holo.id], [holo.id])

    assert await wishlist_repo.count_for(player.id) == 1


# ── Remove ────────────────────────────────────────────────────────────────────

async def test_remove_wishes_deletes_the_named_prints(
    wishlist_repo: WishlistRepository,
    make_print,
    make_wish,
    player,
    print_,
    card,
) -> None:
    holo = await make_print(card_id=card.id, variant="Holofoil")
    await make_wish(print_id=holo.id)
    await make_wish(print_id=print_.id)

    await wishlist_repo.remove_wishes(player.id, [holo.id])

    wishes = await wishlist_repo.get_wishes(player.id)

    assert _print_ids(wishes) == [print_.id]


async def test_remove_wishes_ignores_a_print_never_wished_for(
    wishlist_repo: WishlistRepository,
    make_print,
    make_wish,
    player,
    card,
) -> None:
    wanted   = await make_print(card_id=card.id, variant="Holofoil")
    unwanted = await make_print(card_id=card.id, variant="Reverse")
    await make_wish(print_id=wanted.id)

    await wishlist_repo.remove_wishes(player.id, [unwanted.id])

    assert await wishlist_repo.count_for(player.id) == 1


async def test_remove_wishes_with_no_prints_is_a_noop(
    wishlist_repo: WishlistRepository,
    make_wish,
    player,
) -> None:
    await make_wish()

    await wishlist_repo.remove_wishes(player.id, [])

    assert await wishlist_repo.count_for(player.id) == 1


# ── Inherited Behaviour ───────────────────────────────────────────────────────

async def test_count_for_counts_only_that_players_wishes(
    wishlist_repo: WishlistRepository,
    make_player,
    make_wish,
    player,
    print_,
) -> None:
    stranger = await make_player()
    await make_wish(player_id=player.id, print_id=print_.id)
    await make_wish(player_id=stranger.id, print_id=print_.id)

    assert await wishlist_repo.count_for(player.id) == 1


async def test_clear_removes_every_wish_the_player_holds(
    wishlist_repo: WishlistRepository,
    make_print,
    make_wish,
    player,
    card,
) -> None:
    holo = await make_print(card_id=card.id, variant="Holofoil")
    await make_wish()
    await make_wish(print_id=holo.id)

    await wishlist_repo.clear(player.id)

    assert await wishlist_repo.get_wishes(player.id) == []


# ── Cascades ──────────────────────────────────────────────────────────────────

async def test_purging_the_player_takes_their_wishes(
    wishlist_repo: WishlistRepository,
    player_repo: PlayerRepository,
    make_wish,
    player,
) -> None:
    await make_wish()

    await player_repo.delete(player.id)

    assert await wishlist_repo.count_for(player.id) == 0


async def test_deleting_the_print_takes_the_wish_with_it(
    wishlist_repo: WishlistRepository,
    print_repo: PrintRepository,
    make_wish,
    player,
    print_,
) -> None:
    """
    A wish cascades where a copy restricts.

    `copies.print_id` blocks the delete, because a copy is property. A
    wish is an intention that means nothing once its print is gone, and
    restricting here would also raise `DeleteRestrictedError` naming
    `PrintRepository.RESTRICTED_BY`, which reads "copies".
    """
    await make_wish(print_id=print_.id)

    await print_repo.delete(print_.id)

    assert await wishlist_repo.count_for(player.id) == 0
