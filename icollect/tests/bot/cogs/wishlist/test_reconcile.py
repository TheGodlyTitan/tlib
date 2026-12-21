from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from api.wishlist import WishlistService
from api.wishlist import WishlistFullError

if TYPE_CHECKING:
    from database.repositories import WishlistRepository
    from database.types import AsyncSession
    from api.content import Catalog


def _print_for(store, row):
    """The catalog print matching a persisted print row."""
    return store.print(row.id)


# ── Eligibility ───────────────────────────────────────────────────────────────

def test_wishable_prints_drops_an_unwishable_one(
    store: Catalog,
    catalog: dict,
) -> None:
    """
    `PrintFlags.UNWISHABLE` finally does something.

    The flag has been declared since the content schema was written
    and read by nothing. This is the behaviour that gives it meaning.
    """
    card     = store.card(catalog["charizard"].id)
    wishable = WishlistService.wishable_prints(card)

    assert catalog["unwishable"].id not in {p.id for p in wishable}
    assert len(wishable) == 3


def test_wishable_prints_is_empty_when_every_print_is_flagged(
    store: Catalog,
    catalog: dict,
) -> None:
    card = store.card(catalog["mewtwo"].id)

    assert WishlistService.wishable_prints(card) == ()


# ── Reconcile ─────────────────────────────────────────────────────────────────

async def test_ticking_prints_writes_one_wish_each(
    service: WishlistService,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    card   = store.card(catalog["charizard"].id)
    holo   = catalog["charizard_prints"][1]
    first  = catalog["charizard_prints"][2]

    await service.set_card_wishes(registered, card, [holo.id, first.id])

    snapshot = await service.load(registered)

    assert {p.id for p in snapshot.prints} == {holo.id, first.id}


async def test_unticking_a_print_removes_only_that_wish(
    service: WishlistService,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    card  = store.card(catalog["charizard"].id)
    holo  = catalog["charizard_prints"][1]
    first = catalog["charizard_prints"][2]
    await service.set_card_wishes(registered, card, [holo.id, first.id])

    await service.set_card_wishes(registered, card, [holo.id])

    snapshot = await service.load(registered)

    assert {p.id for p in snapshot.prints} == {holo.id}


async def test_ticking_nothing_clears_the_card(
    service: WishlistService,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    card = store.card(catalog["charizard"].id)
    holo = catalog["charizard_prints"][1]
    await service.set_card_wishes(registered, card, [holo.id])

    await service.set_card_wishes(registered, card, [])

    assert (await service.load(registered)).is_empty is True


async def test_reconciling_one_card_leaves_another_alone(
    service: WishlistService,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    charizard = store.card(catalog["charizard"].id)
    pidgey    = store.card(catalog["pidgey"].id)
    holo      = catalog["charizard_prints"][1]

    await service.set_card_wishes(registered, charizard, [holo.id])
    await service.set_card_wishes(
        registered, pidgey, [catalog["pidgey_print"].id],
    )

    await service.set_card_wishes(registered, pidgey, [])

    snapshot = await service.load(registered)

    assert {p.id for p in snapshot.prints} == {holo.id}


async def test_submitting_the_same_ticks_twice_changes_nothing(
    service: WishlistService,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    card = store.card(catalog["charizard"].id)
    holo = catalog["charizard_prints"][1]

    await service.set_card_wishes(registered, card, [holo.id])
    await service.set_card_wishes(registered, card, [holo.id])

    assert await service.count_wishes(registered) == 1


async def test_an_unwishable_print_cannot_be_written_by_ticking_it(
    service: WishlistService,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    """
    The flag is enforced on submit, not only when the modal is built.

    A modal is built from the catalog and submitted later, and its values
    arrive as plain strings, so a stale or forged submit must not be
    able to write a print the content author excluded.
    """
    card = store.card(catalog["charizard"].id)

    await service.set_card_wishes(
        registered, card, [catalog["unwishable"].id],
    )

    assert await service.count_wishes(registered) == 0


# ── Prefill ───────────────────────────────────────────────────────────────────

async def test_wished_prints_reports_only_that_cards_prints(
    service: WishlistService,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    charizard = store.card(catalog["charizard"].id)
    pidgey    = store.card(catalog["pidgey"].id)
    holo      = catalog["charizard_prints"][1]

    await service.set_card_wishes(registered, charizard, [holo.id])
    await service.set_card_wishes(
        registered, pidgey, [catalog["pidgey_print"].id],
    )

    assert await service.wished_prints(registered, charizard) == {holo.id}


# ── The Cap ───────────────────────────────────────────────────────────────────

async def test_a_submit_past_the_cap_is_refused(
    session: AsyncSession,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    service = WishlistService(session, catalog=store, max_entries=2)
    card   = store.card(catalog["charizard"].id)
    prints = catalog["charizard_prints"]

    with pytest.raises(WishlistFullError) as raised:
        await service.set_card_wishes(
            registered, card, [p.id for p in prints],
        )

    assert raised.value.wanted == 3
    assert raised.value.capacity == 2
    assert raised.value.overflow == 1


async def test_a_refused_submit_writes_nothing(
    session: AsyncSession,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    service = WishlistService(session, catalog=store, max_entries=2)
    card   = store.card(catalog["charizard"].id)
    prints = catalog["charizard_prints"]

    with pytest.raises(WishlistFullError):
        await service.set_card_wishes(
            registered, card, [p.id for p in prints],
        )

    assert await service.count_wishes(registered) == 0


async def test_swapping_one_print_for_another_at_the_cap_is_allowed(
    session: AsyncSession,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    """
    The cap is a delta, not a sum.

    A player at their limit who unticks one print and ticks another
    ends at the same total. Scoring the submit as current plus ticked
    would refuse them, which is the arithmetic mistake this pins.
    """
    service = WishlistService(session, catalog=store, max_entries=1)
    card  = store.card(catalog["charizard"].id)
    holo  = catalog["charizard_prints"][1]
    first = catalog["charizard_prints"][2]

    await service.set_card_wishes(registered, card, [holo.id])
    await service.set_card_wishes(registered, card, [first.id])

    snapshot = await service.load(registered)

    assert {p.id for p in snapshot.prints} == {first.id}


async def test_the_cap_counts_wishes_on_other_cards(
    session: AsyncSession,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    service = WishlistService(session, catalog=store, max_entries=1)
    charizard = store.card(catalog["charizard"].id)
    pidgey    = store.card(catalog["pidgey"].id)

    await service.set_card_wishes(
        registered, pidgey, [catalog["pidgey_print"].id],
    )

    with pytest.raises(WishlistFullError):
        await service.set_card_wishes(
            registered, charizard, [catalog["charizard_prints"][1].id],
        )


async def test_clearing_a_card_is_never_refused(
    session: AsyncSession,
    store: Catalog,
    catalog: dict,
    registered: int,
) -> None:
    service = WishlistService(session, catalog=store, max_entries=1)
    card = store.card(catalog["charizard"].id)
    await service.set_card_wishes(
        registered, card, [catalog["charizard_prints"][1].id],
    )

    await service.set_card_wishes(registered, card, [])

    assert await service.count_wishes(registered) == 0
