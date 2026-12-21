from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy import (
    select,
    update,
    func,
)

from database.models import PlayerBalance
from lib.enums import Currency

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from lib.types import (
        CurrencyAmounts,
        PlayerID,
    )


__all__ = (
    "BalanceRepository",
)


class BalanceRepository(
    PlayerStateRepository[PlayerBalance]
):
    """
    Data access layer for PlayerBalance models — one row per player per
    currency they actually hold.

    Rows are created on demand
    --------------------------
    There are nine currencies and a new player has a real balance in one
    or two of them, so onboarding no longer writes nine rows of which
    seven stay at zero for the account's whole life. Every credit is an
    upsert: `+5 gold` creates the gold row at 5 or adds 5 to the existing
    one, and the caller cannot tell which happened.

    The cost of that is a rule the reads have to keep: **a missing row and
    a zero balance are the same statement about the world.** `get_balance`
    returns 0 rather than None for a currency the player has never held,
    and `get_balances` fills every currency in so a caller can index the
    result without a `.get` and a default. Anything that distinguished the
    two would be reading an implementation detail of when the row happened
    to be written.

    Debits are guarded, not clamped
    -------------------------------
    `ck_player_balance_non_negative` makes an overdraft an
    `IntegrityError` rather than a negative balance, which is the right
    guarantee and the wrong error to surface from a purchase. So a debit
    carries its own `balance >= amount` clause and reports "did not
    apply" by returning None: a debit against a missing row and a debit
    beyond the funds are both refusals, and neither is an exception the
    caller has to catch. What a refusal *means* — an error embed, a
    rollback — is the service's decision.

    No business logic — raw data access only. This layer never decides
    whether a player can afford something, only whether the row it was
    asked to write permitted the write.
    """

    MODEL: ClassVar[type[PlayerBalance]] = PlayerBalance

    # Deterministic order for multi-row reads, so a balances listing does
    # not reshuffle between calls.
    ORDER_BY: ClassVar[tuple[str, ...]] = ("currency",)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _row(
        self,
        player_id: PlayerID,
        currency:  Currency,
    ) -> tuple:
        """
        Render the clauses identifying one player's balance in one
        currency.

        The whole primary key, spelled once — every read and write here
        addresses a row this way, and the two-column key is easy to
        half-remember.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        currency : `Currency`
            The currency.

        Returns
        -------
        `tuple`
            The clauses, to be spread into a query.
        """
        return (
            PlayerBalance.player_id == player_id,
            PlayerBalance.currency  == currency,
        )

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_balance(
        self,
        player_id: PlayerID,
        currency:  Currency,
        /,
    ) -> int:
        """
        Return a player's balance in one currency.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        currency : `Currency`
            The currency to read.

        Returns
        -------
        `int`
            The balance, or 0 if the player holds no row for it.
        """
        result = await self.session.execute(
            select(PlayerBalance.balance).where(*self._row(player_id, currency))
        )
        return result.scalar_one_or_none() or 0

    async def get_balances(self, player_id: PlayerID, /) -> CurrencyAmounts:
        """
        Return a player's balance in every currency.

        Every `Currency` member is present in the result whether the
        player holds a row for it or not, so a caller can index the
        mapping directly. Reads the two columns rather than the rows —
        a balances panel wants nine integers, not nine ORM instances.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `CurrencyAmounts`
            Currency to balance, zero-filled.
        """
        result = await self.session.execute(
            select(PlayerBalance.currency, PlayerBalance.balance)
            .where(PlayerBalance.player_id == player_id)
        )
        balances: CurrencyAmounts = {currency: 0 for currency in Currency}
        balances.update(dict(result.all()))
        return balances

    async def get_held(self, player_id: PlayerID, /) -> CurrencyAmounts:
        """
        Return only the currencies a player actually holds a row for.

        The unfilled counterpart to `get_balances`, for the cases that
        care about the rows themselves — an admin audit, or a check on
        how much state an account has accumulated. Rows sitting at zero
        are included: they exist, and that is what this read reports.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `CurrencyAmounts`
            Currency to balance, for existing rows only.
        """
        result = await self.session.execute(
            select(PlayerBalance.currency, PlayerBalance.balance)
            .where(PlayerBalance.player_id == player_id)
            .order_by(PlayerBalance.currency)
        )
        return dict(result.all())

    # ── Credit ────────────────────────────────────────────────────────────────

    async def add_balance(
        self,
        player_id: PlayerID,
        currency:  Currency,
        amount:    int,
    ) -> int:
        """
        Credit a player's balance, creating the row if they hold none.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to credit.
        currency : `Currency`
            The currency to credit.
        amount : `int`
            The amount to add, as a positive magnitude. Zero is a no-op
            that still creates the row.

        Returns
        -------
        `int`
            The balance after the credit.
        """
        return await self._upsert(
            dict(player_id=player_id, currency=currency, balance=amount),
            on_conflict = {"balance": PlayerBalance.balance + amount},
            returning   = PlayerBalance.balance,
        )

    async def add_balances(
        self,
        player_id: PlayerID,
        amounts:   CurrencyAmounts,
    ) -> CurrencyAmounts:
        """
        Credit several currencies at once.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to credit.
        amounts : `CurrencyAmounts`
            Currency to amount. Non-positive amounts are skipped rather
            than written, so a reward mapping carrying zeroes does not
            create rows for currencies the player never earned.

        Returns
        -------
        `CurrencyAmounts`
            The balance after the credit, for each currency credited.
            Skipped currencies are absent.
        """
        credited: CurrencyAmounts = {}
        for currency, amount in amounts.items():
            if amount > 0:
                credited[currency] = await self.add_balance(
                    player_id, currency, amount
                )
        return credited

    # ── Debit ─────────────────────────────────────────────────────────────────

    async def deduct_balance(
        self,
        player_id: PlayerID,
        currency:  Currency,
        amount:    int,
    ) -> int | None:
        """
        Debit a player's balance, if they can cover it.

        The `balance >= amount` clause is what keeps this from ever
        raising: a debit the player cannot cover matches no row and
        writes nothing, rather than tripping the non-negative check
        constraint. A missing row is the same case — see the class
        docstring.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to debit.
        currency : `Currency`
            The currency to debit.
        amount : `int`
            The amount to subtract, as a positive magnitude.

        Returns
        -------
        `int` | `None`
            The balance after the debit, or None if it did not apply —
            the player holds no row for that currency, or not enough in
            it.
        """
        result = await self.session.execute(
            update(PlayerBalance)
            .where(*self._row(player_id, currency), PlayerBalance.balance >= amount)
            .values(balance=PlayerBalance.balance - amount)
            .returning(PlayerBalance.balance)
        )
        return result.scalar_one_or_none()

    async def deduct_balances(
        self,
        player_id: PlayerID,
        amounts:   CurrencyAmounts,
    ) -> CurrencyAmounts:
        """
        Debit several currencies at once, each independently.

        Deliberately *not* atomic across currencies: a caller that needs
        all-or-nothing compares the result's keys against what it asked
        for and raises, which rolls the whole session back. Deciding that
        is policy, and policy does not live here.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to debit.
        amounts : `CurrencyAmounts`
            Currency to amount, as positive magnitudes. Non-positive
            amounts are skipped.

        Returns
        -------
        `CurrencyAmounts`
            The balance after the debit, for each currency that applied.
            A currency the player could not cover is absent, which is how
            a caller detects a partial debit.
        """
        debited: CurrencyAmounts = {}
        for currency, amount in amounts.items():
            if amount <= 0:
                continue
            balance = await self.deduct_balance(player_id, currency, amount)
            if balance is not None:
                debited[currency] = balance
        return debited

    # ── Set ───────────────────────────────────────────────────────────────────

    async def set_balance(
        self,
        player_id: PlayerID,
        currency:  Currency,
        amount:    int,
    ) -> int:
        """
        Set a player's balance in one currency to an exact value,
        creating the row if they hold none.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to write.
        currency : `Currency`
            The currency to set.
        amount : `int`
            The exact balance. Must be non-negative — a negative value
            trips `ck_player_balance_non_negative`, deliberately, since
            unlike a debit there is no reading of "set it to -5" that the
            caller could have meant.

        Returns
        -------
        `int`
            The balance after the write.
        """
        return await self._upsert(
            dict(player_id=player_id, currency=currency, balance=amount),
            on_conflict = {"balance": amount},
            returning   = PlayerBalance.balance,
        )

    async def set_balances(
        self,
        player_id: PlayerID,
        amounts:   CurrencyAmounts,
    ) -> CurrencyAmounts:
        """
        Set several currencies to exact values.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to write.
        amounts : `CurrencyAmounts`
            Currency to exact balance. Zero is written, not skipped —
            "set this to zero" is a real instruction, where "add zero"
            is not.

        Returns
        -------
        `CurrencyAmounts`
            The balance after the write, for each currency set.
        """
        return {
            currency: await self.set_balance(player_id, currency, amount)
            for currency, amount in amounts.items()
        }

    # ── Counts ────────────────────────────────────────────────────────────────

    async def total_balance(self, currency: Currency, /) -> int:
        """
        Return the sum of every player's balance in one currency.

        The economy-wide figure — how much of a currency exists in
        circulation. Summed in the database rather than by reading every
        row, which is the difference between one integer and one row per
        player.

        Parameters
        ----------
        currency : `Currency`
            The currency to total.

        Returns
        -------
        `int`
            The sum, or 0 if no player holds any.
        """
        result = await self.session.execute(
            select(func.coalesce(func.sum(PlayerBalance.balance), 0))
            .where(PlayerBalance.currency == currency)
        )
        return result.scalar_one()
