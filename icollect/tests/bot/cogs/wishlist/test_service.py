from __future__ import annotations
from typing import TYPE_CHECKING

from api.wishlist import WishlistService
from api.accounts import AccountStatus

if TYPE_CHECKING:
    from api.accounts import AccountService
    from database.repositories import WishlistRepository
    from database.types import AsyncSession
    from api.content import Catalog


# ── Availability ──────────────────────────────────────────────────────────────

async def test_load_is_unavailable_for_an_id_that_never_registered(
    service: WishlistService,
    user,
) -> None:
    snapshot = await service.load(user.id)

    assert snapshot.is_available is False
    assert snapshot.status is AccountStatus.NONE


async def test_load_is_unavailable_for_a_deleted_account(
    service: WishlistService,
    accounts: AccountService,
    registered: int,
) -> None:
    await accounts.unregister(registered)

    snapshot = await service.load(registered)

    assert snapshot.is_available is False


async def test_an_unavailable_snapshot_carries_no_prints(
    service: WishlistService,
    accounts: AccountService,
    wishes: WishlistRepository,
    catalog: dict,
    registered: int,
) -> None:
    # The early return has to happen before the table is read, or a
    # deleted player's list would leak through an unavailable snapshot.
    plain = catalog["charizard_prints"][0]
    await wishes.set_card_wishes(registered, [], [plain.id])
    await accounts.unregister(registered)

    snapshot = await service.load(registered)

    assert snapshot.is_available is False
    assert snapshot.prints == ()


# ── Loading ───────────────────────────────────────────────────────────────────

async def test_load_is_empty_for_a_player_who_wants_nothing(
    service: WishlistService,
    registered: int,
) -> None:
    snapshot = await service.load(registered)

    assert snapshot.is_available is True
    assert snapshot.is_empty is True
    assert snapshot.count == 0


async def test_load_resolves_each_wish_to_its_catalog_print(
    service: WishlistService,
    wishes: WishlistRepository,
    catalog: dict,
    registered: int,
) -> None:
    holo = catalog["charizard_prints"][1]
    await wishes.set_card_wishes(registered, [], [holo.id])

    snapshot = await service.load(registered)

    assert [p.id for p in snapshot.prints] == [holo.id]
    assert snapshot.prints[0].name == "Charizard [Holofoil]"


async def test_load_keeps_three_prints_of_one_card_apart(
    service: WishlistService,
    wishes: WishlistRepository,
    catalog: dict,
    registered: int,
) -> None:
    prints = catalog["charizard_prints"]
    await wishes.set_card_wishes(registered, [], [p.id for p in prints])

    snapshot = await service.load(registered)

    assert snapshot.count == 3
    assert len({p.card_id for p in snapshot.prints}) == 1


async def test_load_drops_a_wish_the_catalog_cannot_name(
    service: WishlistService,
    wishes: WishlistRepository,
    catalog: dict,
    registered: int,
    session: AsyncSession,
) -> None:
    """
    A row whose print is absent from the catalog leaves no blank row.

    The store is built once per test, so a print added afterwards is in
    the database and not in the catalog — which is exactly the state a
    content sync leaves between syncing and rebuilding.
    """
    from tests.database.helpers import persist
    from tests.database.factories import build_print

    holo  = catalog["charizard_prints"][1]
    later = build_print(catalog["charizard"].id, variant="Shadowless")
    await persist(session, later)

    await wishes.set_card_wishes(registered, [], [holo.id, later.id])

    snapshot = await service.load(registered)

    assert [p.id for p in snapshot.prints] == [holo.id]


async def test_clear_wishes_clears_rows_the_catalog_cannot_name(
    service: WishlistService,
    wishes: WishlistRepository,
    catalog: dict,
    registered: int,
    session: AsyncSession,
) -> None:
    """
    Clearing empties the table, not the page.

    A row the page cannot render still spends a slot, so a clear
    that only dropped what was on screen would report an empty list
    while the cap still counted the rest.
    """
    from tests.database.helpers import persist
    from tests.database.factories import build_print

    holo  = catalog["charizard_prints"][1]
    later = build_print(catalog["charizard"].id, variant="Shadowless")
    await persist(session, later)

    await wishes.set_card_wishes(registered, [], [holo.id, later.id])

    await service.clear_wishes(registered)

    assert await service.count_wishes(registered) == 0


# ── Capacity ──────────────────────────────────────────────────────────────────

async def test_capacity_comes_from_config(
    session: AsyncSession,
    store: Catalog,
    registered: int,
) -> None:
    service = WishlistService(session, catalog=store, max_entries=3)

    snapshot = await service.load(registered)

    assert snapshot.capacity == 3


async def test_count_wishes_counts_rows_the_catalog_cannot_name(
    service: WishlistService,
    wishes: WishlistRepository,
    catalog: dict,
    registered: int,
    session: AsyncSession,
) -> None:
    """
    An unrenderable wish still spends a slot.

    `load` drops it from the page, so counting the snapshot would let a
    player exceed the cap by wishing for prints the catalog has not
    caught up with. The cap is checked against this instead.
    """
    from tests.database.helpers import persist
    from tests.database.factories import build_print

    holo  = catalog["charizard_prints"][1]
    later = build_print(catalog["charizard"].id, variant="Shadowless")
    await persist(session, later)

    await wishes.set_card_wishes(registered, [], [holo.id, later.id])

    snapshot = await service.load(registered)

    assert snapshot.count == 1
    assert await service.count_wishes(registered) == 2
