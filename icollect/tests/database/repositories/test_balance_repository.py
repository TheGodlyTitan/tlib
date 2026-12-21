from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from sqlalchemy.exc import IntegrityError

from lib.enums import Currency

if TYPE_CHECKING:
    from database.repositories.players import BalanceRepository


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_balance_declares_the_expected_tiers(
    balance_repo: BalanceRepository,
) -> None:
    # Not a CrudRepository: PlayerBalance has no `id`, its key is
    # (player_id, currency), so the id-keyed lifecycle would fail on first
    # call rather than at import.
    assert balance_repo.PLAYER_KEY == "player_id"
    assert balance_repo.ORDER_BY == ("currency",)
    assert not hasattr(balance_repo, "get_all")
    assert not hasattr(balance_repo, "soft_delete")


async def test_the_conflict_target_is_the_composite_key(
    balance_repo: BalanceRepository,
) -> None:
    # Derived from the table rather than declared, so a composite key
    # needs no restating and cannot fall out of step with the model.
    assert balance_repo._primary_key == ["player_id", "currency"]


# ── Lazy Rows ─────────────────────────────────────────────────────────────────

async def test_a_player_starts_with_no_balance_rows(
    balance_repo: BalanceRepository,
    player,
) -> None:
    assert await balance_repo.count_for(player.id) == 0


async def test_get_balance_is_zero_for_a_currency_with_no_row(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # A missing row and a zero balance are the same statement about the
    # world — the rule every read here keeps.
    assert await balance_repo.get_balance(player.id, Currency.GOLD) == 0


async def test_a_credit_creates_the_row(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    assert await balance_repo.count_for(player.id) == 1


async def test_a_credit_to_an_existing_row_adds_to_it(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    assert await balance_repo.add_balance(player.id, Currency.COIN, 50) == 150
    assert await balance_repo.count_for(player.id) == 1


async def test_a_credit_returns_the_new_balance_on_both_paths(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # The upsert returns a column rather than the entity, because
    # RETURNING the entity would hand back the session's cached instance
    # with its pre-upsert value on the second call.
    first  = await balance_repo.add_balance(player.id, Currency.COIN, 10)
    second = await balance_repo.add_balance(player.id, Currency.COIN, 10)

    assert (first, second) == (10, 20)


async def test_state_cannot_be_created_for_an_unregistered_id(
    balance_repo: BalanceRepository,
) -> None:
    # Lazy is not unbounded: the foreign key means a row is created on
    # demand only for a demand a real account made.
    with pytest.raises(IntegrityError):
        await balance_repo.add_balance(999_999_999, Currency.COIN, 10)


# ── Retrieve ──────────────────────────────────────────────────────────────────

async def test_get_balances_fills_every_currency(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # A caller can index the result without a `.get` and a default.
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    balances = await balance_repo.get_balances(player.id)

    assert set(balances) == set(Currency)
    assert balances[Currency.COIN] == 100
    assert balances[Currency.SHINEDUST] == 0


async def test_get_balances_is_scoped_to_the_player(
    balance_repo: BalanceRepository,
    player,
    make_player,
) -> None:
    other = await make_player()
    await balance_repo.add_balance(player.id, Currency.COIN, 100)
    await balance_repo.add_balance(other.id, Currency.COIN, 500)

    assert (await balance_repo.get_balances(player.id))[Currency.COIN] == 100


async def test_get_held_returns_only_existing_rows(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # The unfilled counterpart — for the cases that care about the rows
    # themselves rather than the balances.
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    assert await balance_repo.get_held(player.id) == {Currency.COIN: 100}


async def test_get_held_includes_a_row_sitting_at_zero(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # It exists, and that is what this read reports.
    await balance_repo.set_balance(player.id, Currency.COIN, 0)

    assert await balance_repo.get_held(player.id) == {Currency.COIN: 0}


# ── Credit [Bulk] ─────────────────────────────────────────────────────────────

async def test_add_balances_credits_each_currency(
    balance_repo: BalanceRepository,
    player,
) -> None:
    result = await balance_repo.add_balances(
        player.id, {Currency.COIN: 100, Currency.GOLD: 5}
    )

    assert result == {Currency.COIN: 100, Currency.GOLD: 5}


async def test_add_balances_skips_zero_amounts(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # A reward mapping carrying zeroes must not create rows for
    # currencies the player never earned.
    result = await balance_repo.add_balances(
        player.id, {Currency.COIN: 100, Currency.GOLD: 0}
    )

    assert result == {Currency.COIN: 100}
    assert await balance_repo.count_for(player.id) == 1


async def test_add_balances_skips_negative_amounts(
    balance_repo: BalanceRepository,
    player,
) -> None:
    result = await balance_repo.add_balances(player.id, {Currency.COIN: -50})

    assert result == {}
    assert await balance_repo.count_for(player.id) == 0


# ── Debit ─────────────────────────────────────────────────────────────────────

async def test_deduct_balance_subtracts_and_returns_the_new_balance(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    assert await balance_repo.deduct_balance(player.id, Currency.COIN, 60) == 40


async def test_deduct_balance_may_take_the_balance_to_zero(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    assert await balance_repo.deduct_balance(player.id, Currency.COIN, 100) == 0


async def test_deduct_balance_refuses_more_than_the_player_holds(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # The guard clause is what keeps the non-negative check constraint
    # from ever surfacing as an IntegrityError from a purchase.
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    assert await balance_repo.deduct_balance(player.id, Currency.COIN, 101) is None


async def test_a_refused_debit_leaves_the_balance_alone(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    await balance_repo.deduct_balance(player.id, Currency.COIN, 500)

    assert await balance_repo.get_balance(player.id, Currency.COIN) == 100


async def test_deduct_balance_refuses_a_currency_with_no_row(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # A debit against a missing row and one beyond the funds are both
    # refusals, reported the same way.
    assert await balance_repo.deduct_balance(player.id, Currency.GOLD, 5) is None


async def test_a_refused_debit_creates_no_negative_row(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.deduct_balance(player.id, Currency.GOLD, 5)

    assert await balance_repo.count_for(player.id) == 0


# ── Debit [Bulk] ──────────────────────────────────────────────────────────────

async def test_deduct_balances_debits_each_currency(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.add_balances(
        player.id, {Currency.COIN: 100, Currency.GOLD: 10}
    )

    result = await balance_repo.deduct_balances(
        player.id, {Currency.COIN: 40, Currency.GOLD: 4}
    )

    assert result == {Currency.COIN: 60, Currency.GOLD: 6}


async def test_deduct_balances_omits_a_currency_it_could_not_cover(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # Deliberately not atomic across currencies — a caller needing
    # all-or-nothing compares the keys and raises, which rolls the
    # session back.
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    result = await balance_repo.deduct_balances(
        player.id, {Currency.COIN: 40, Currency.GOLD: 4}
    )

    assert result == {Currency.COIN: 60}


async def test_deduct_balances_skips_non_positive_amounts(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    result = await balance_repo.deduct_balances(
        player.id, {Currency.COIN: 0, Currency.GOLD: -5}
    )

    assert result == {}
    assert await balance_repo.get_balance(player.id, Currency.COIN) == 100


# ── Set ───────────────────────────────────────────────────────────────────────

async def test_set_balance_creates_the_row_at_the_exact_value(
    balance_repo: BalanceRepository,
    player,
) -> None:
    assert await balance_repo.set_balance(player.id, Currency.COIN, 42) == 42


async def test_set_balance_overwrites_an_existing_row(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    assert await balance_repo.set_balance(player.id, Currency.COIN, 7) == 7


async def test_set_balance_writes_zero(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # "Set this to zero" is a real instruction, where "add zero" is not.
    await balance_repo.add_balance(player.id, Currency.COIN, 100)

    assert await balance_repo.set_balance(player.id, Currency.COIN, 0) == 0


async def test_set_balance_rejects_a_negative_value(
    balance_repo: BalanceRepository,
    player,
) -> None:
    # Unlike a debit there is no reading of "set it to -5" the caller
    # could have meant, so the check constraint is the right answer.
    with pytest.raises(IntegrityError):
        await balance_repo.set_balance(player.id, Currency.COIN, -5)


async def test_set_balances_writes_each_currency(
    balance_repo: BalanceRepository,
    player,
) -> None:
    result = await balance_repo.set_balances(
        player.id, {Currency.COIN: 10, Currency.GOLD: 0}
    )

    assert result == {Currency.COIN: 10, Currency.GOLD: 0}
    assert await balance_repo.count_for(player.id) == 2


# ── Totals ────────────────────────────────────────────────────────────────────

async def test_total_balance_sums_across_players(
    balance_repo: BalanceRepository,
    player,
    make_player,
) -> None:
    other = await make_player()
    await balance_repo.add_balance(player.id, Currency.COIN, 100)
    await balance_repo.add_balance(other.id, Currency.COIN, 250)

    assert await balance_repo.total_balance(Currency.COIN) == 350


async def test_total_balance_is_scoped_to_one_currency(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.add_balance(player.id, Currency.COIN, 100)
    await balance_repo.add_balance(player.id, Currency.GOLD, 5)

    assert await balance_repo.total_balance(Currency.GOLD) == 5


async def test_total_balance_is_zero_when_nobody_holds_any(
    balance_repo: BalanceRepository,
) -> None:
    # coalesce, not None — SUM over no rows is NULL.
    assert await balance_repo.total_balance(Currency.COIN) == 0


# ── Clear ─────────────────────────────────────────────────────────────────────

async def test_clear_removes_every_row_for_a_player(
    balance_repo: BalanceRepository,
    player,
) -> None:
    await balance_repo.add_balances(
        player.id, {Currency.COIN: 100, Currency.GOLD: 5}
    )

    await balance_repo.clear(player.id)

    assert await balance_repo.count_for(player.id) == 0


async def test_clear_leaves_other_players_alone(
    balance_repo: BalanceRepository,
    player,
    make_player,
) -> None:
    other = await make_player()
    await balance_repo.add_balance(player.id, Currency.COIN, 100)
    await balance_repo.add_balance(other.id, Currency.COIN, 100)

    await balance_repo.clear(player.id)

    assert await balance_repo.get_balance(other.id, Currency.COIN) == 100


# ── Existence ─────────────────────────────────────────────────────────────────

async def test_exists_reports_whether_the_player_holds_any_row(
    balance_repo: BalanceRepository,
    player,
) -> None:
    assert await balance_repo.exists(player.id) is False

    await balance_repo.add_balance(player.id, Currency.COIN, 1)

    assert await balance_repo.exists(player.id) is True
