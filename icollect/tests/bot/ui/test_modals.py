"""
`CallbackModal`'s shared submit, and the helpers the modals build from.

Thirteen modals carried their own copy of "stash the callback, read the
fields, hand the payload over", and two of them carried their own copy
of the typed-word confirmation that gates a deletion — including the
word itself, declared twice. They now share one base and one set of
helpers, so these pin the part they stopped owning.

Two cases are worth the most. A `None` payload has to reach the page
rather than be dropped, because five modals report an unparseable field
that way and a base that swallowed it would answer nothing. And the
admin delete modal has to keep its confirmation *under* the choice it
confirms: `Modal.__init_subclass__` orders a base's fields ahead of a
subclass's, which is the reason the field is built by a helper called
in the class body instead of inherited.

`ui.TextInput.value` is populated from the submitted payload, so these
set `_value` directly, the way the selects suite sets `_values`.

No real `IconRegistry`: an option needs an emoji lookup to return some
string, and icon loading is `bot.icons`' own behaviour.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from lib.enums import (
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    CardRarity,
    Currency,
)

from bot.ui import (
    MAX_SELECT_OPTIONS,
    supertype_options,
    DeleteAccountModal,
    currency_options,
    subtype_options,
    energy_options,
    rarity_options,
    CancelGradingModal,
    whole_number,
    CallbackModal,
    DeleteModal,
    confirmed,
)

if TYPE_CHECKING:
    from typing import Any


class FakeIcons:
    def get_currency(self, currency: Currency) -> str:
        return f":{currency.value}:"

    def get_supertype(self, supertype: CardSupertype) -> str:
        return f":{supertype.value}:"

    def get_energy(self, energy: CardEnergy) -> str:
        return f":{energy.name.lower()}:"

    def get_rarity(self, rarity: CardRarity) -> str:
        return f":{rarity.value}:"


class FakeInteraction:
    pass


class ReadingModal(CallbackModal[str | None], title="Reading"):
    """Carries no fields, so the base's submit path is all it exercises."""

    def __init__(self, on_submit: Any, payload: str | None) -> None:
        super().__init__(on_submit)
        self._payload = payload

    def _read(self) -> str | None:
        return self._payload


ICONS = FakeIcons()


async def submit(payload: str | None) -> list:
    reported = []

    async def on_submit(interaction, value) -> None:
        reported.append(value)

    await ReadingModal(on_submit, payload).on_submit(FakeInteraction())
    return reported


async def nothing(interaction, value) -> None:
    pass


# ── The shared submit ─────────────────────────────────────────────────────────

async def test_what_read_returns_reaches_the_submit_callback() -> None:
    assert await submit("picked") == ["picked"]


async def test_an_unreadable_field_reaches_the_callback_as_none() -> None:
    """
    A modal cannot reject a value and reopen itself, so an unparseable
    field resolves to `None` and the page says what was wrong. A base
    that dropped it would leave the interaction answering nothing.
    """
    assert await submit(None) == [None]


# ── Confirmation ──────────────────────────────────────────────────────────────

def test_the_confirmation_word_passes_bar_space_and_case() -> None:
    assert confirmed("DELETE")
    assert confirmed("  delete  ")
    assert confirmed("Delete")


def test_a_near_miss_is_refused_rather_than_accepted() -> None:
    assert not confirmed("deleted")
    assert not confirmed("del")
    assert not confirmed("")
    assert not confirmed(None)


def test_a_modal_that_is_not_a_deletion_asks_for_its_own_word() -> None:
    """
    Cancelling a grading submission is not a deletion, so typing
    DELETE into it has to fail the way any other wrong word does.
    """
    assert confirmed("cancel", "CANCEL")
    assert not confirmed("DELETE", "CANCEL")

    field = CancelGradingModal.confirm.component
    assert field.placeholder == "CANCEL"
    assert field.max_length  == len("CANCEL")


def test_the_delete_modal_keeps_confirmation_under_the_choice() -> None:
    """
    `Modal.__init_subclass__` walks `reversed(cls.__mro__)`, so a field
    inherited from a base sorts ahead of every field the subclass
    declares and no subclass can move it back. Building the field in
    the class body instead is what keeps the confirmation below the
    permanence it confirms.
    """
    fields = [label.text for label in DeleteModal(nothing).children]

    assert fields == ["Permanence", "Confirmation"]


def test_one_players_confirm_wording_does_not_leak_into_the_next() -> None:
    purge = DeleteAccountModal(nothing, permanent=True)
    soft  = DeleteAccountModal(nothing, permanent=False)

    assert "cannot be restored" in purge.confirm.description
    assert "cannot be restored" not in soft.confirm.description


def test_a_confirmation_longer_than_the_word_cannot_be_typed() -> None:
    field = DeleteModal(nothing).confirm.component

    assert field.max_length == len("DELETE")


# ── Whole numbers ─────────────────────────────────────────────────────────────

def test_a_run_of_digits_reads_as_a_number() -> None:
    assert whole_number("12500")   == 12500
    assert whole_number("  42  ")  == 42
    assert whole_number("0")       == 0


def test_a_signed_or_non_numeric_entry_reads_as_none() -> None:
    """
    The sign is refused on purpose. This parses a count, a total or an
    ID, none of which can be negative; the one field that takes a
    signed amount is `BalanceModal`, which reads its own.
    """
    assert whole_number("-5")    is None
    assert whole_number("+5")    is None
    assert whole_number("12.5")  is None
    assert whole_number("twelve") is None
    assert whole_number("")      is None
    assert whole_number(None)    is None


# ── Currency options ──────────────────────────────────────────────────────────

def test_each_currency_option_carries_its_label_and_emoji() -> None:
    option = currency_options(ICONS, [Currency.SHOP_TICKET])[0]

    assert option.label      == "Shop Ticket"
    assert option.value      == Currency.SHOP_TICKET.value
    assert str(option.emoji) == ":shop_ticket:"


def test_only_the_named_default_currency_opens_selected() -> None:
    offered = [Currency.COIN, Currency.GOLD]
    options = currency_options(ICONS, offered, Currency.GOLD)

    assert [option.default for option in options] == [False, True]


def test_naming_no_default_leaves_every_currency_unselected() -> None:
    options = currency_options(ICONS, list(Currency))

    assert not any(option.default for option in options)


# ── Card options ──────────────────────────────────────────────────────────────

def test_a_card_option_builder_reads_in_enum_order_not_in_among_order() -> None:
    """
    The whole reason these iterate the enum. `among` arrives as a set
    gathered off a page of cards and carries no order of its own, so a
    builder that iterated it would reorder the select between pages.
    """
    backwards = list(reversed(list(CardSupertype)))
    declared  = ["POKEMON", "TRAINER", "ENERGY"]

    from_a_set      = supertype_options(ICONS, among=set(backwards))
    from_a_sequence = supertype_options(ICONS, among=backwards)

    assert [option.value for option in from_a_set]      == declared
    assert [option.value for option in from_a_sequence] == declared


def test_among_narrows_a_card_option_builder_to_what_it_holds() -> None:
    present = {CardEnergy.WATER, CardEnergy.COLORLESS}
    options = energy_options(ICONS, among=present)

    assert [option.label for option in options] == ["Colorless", "Water"]


def test_an_empty_among_builds_no_options_at_all() -> None:
    """
    Not an error. Discord refuses a select carrying no options, so the
    caller drops or disables the control — `OptionsModal._apply` does.
    """
    assert supertype_options(ICONS, among=set()) == []
    assert energy_options(ICONS, among=set())    == []
    assert subtype_options(among=set())          == []


def test_a_bitmask_filter_ticks_every_type_it_names() -> None:
    options = energy_options(ICONS, active=CardEnergy.FIRE | CardEnergy.WATER)
    ticked  = [option.label for option in options if option.default]

    assert ticked == ["Fire", "Water"]


def test_a_collection_filter_ticks_every_supertype_it_names() -> None:
    options = supertype_options(ICONS, active=(CardSupertype.ENERGY,))

    assert [option.default for option in options] == [False, False, True]


def test_every_card_option_carries_the_value_its_modal_reads_back() -> None:
    """
    Each modal resolves the submitted string back through the enum, so
    the `value` has to be the spelling that lookup uses: the member name
    for the three that go through `Enum[...]`, and the slug for the one
    that goes through `CardRarity(...)`.
    """
    supertype = supertype_options(ICONS)[0].value
    energy    = energy_options(ICONS)[0].value
    subtype   = subtype_options()[0].value

    assert CardSupertype[supertype] is CardSupertype.POKEMON
    assert CardEnergy[energy]       is CardEnergy.COLORLESS
    assert CardSubtypes[subtype]    is CardSubtypes.BASIC

    rarity = CardRarity.TCG_RARE
    assert CardRarity(rarity_options(ICONS, [rarity])[0].value) is rarity


def test_a_subtype_option_carries_no_emoji_and_its_exception_label() -> None:
    """
    No `get_subtype` exists on the registry, so the builder takes no
    `IconRegistry` at all. The label comes from `CardSubtypes.label`,
    which honours the casing exceptions rather than title-casing.
    """
    options = subtype_options(among={CardSubtypes.TAG_TEAM, CardSubtypes.BASIC})

    assert [option.label for option in options] == ["Basic", "TAG TEAM"]
    assert all(option.emoji is None for option in options)


def test_the_subtype_enum_holds_more_members_than_a_select_may_carry() -> None:
    """
    Which is why `among` is what makes `subtype_options` usable rather
    than an optional narrowing. Trimming stays the caller's.
    """
    assert len(subtype_options()) > MAX_SELECT_OPTIONS


def test_rarity_options_offer_the_rarities_exactly_as_given() -> None:
    """
    The one card builder that does not iterate its enum: the card
    catalog orders rarities by the pull chance the expansion's sets
    configure, which is per-expansion and nothing the enum knows.
    """
    ordered = [CardRarity.TCG_RARE, CardRarity.TCG_COMMON]
    options = rarity_options(ICONS, ordered, active={CardRarity.TCG_COMMON})

    assert [option.value for option in options] == [r.value for r in ordered]
    assert [option.default for option in options] == [False, True]
    assert rarity_options(ICONS, []) == []
