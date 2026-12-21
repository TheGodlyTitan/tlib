from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from datetime import timedelta, datetime, UTC

from bot.embeds import GradingHistoryEmbed
from bot.ui import (
    GradingHistoryPage,
    GradingGuidePage,
    GradingHomePage,
    GradingScreen,
    GradingView,
)
from bot.ui.buttons import BackButton
from bot.ui.selects.grading import SlotAction
from lib.enums import (
    CardSupertype,
    GradingStatus,
    CardSubtypes,
    CardRarity,
    CardEnergy,
    CopyGrade,
)

from tests.database.helpers import persist
from tests.database.factories import build_submission

from .conftest import FakeIcons

if TYPE_CHECKING:
    from typing import Awaitable, Callable, Sequence
    from discord import Embed
    from database.models import CardCopy
    from database.types import AsyncSession
    from database.repositories import GradingRepository
    from api.grading import GradingBoard, GradingService
    from .conftest import (
        FakeInteraction,
        FakeBot,
    )


type LoadBoard = Callable[[int], Awaitable[GradingBoard]]
type MakeOwned = Callable[..., Awaitable[CardCopy]]


# The length tests below render the embed over three frozen
# dataclasses rather than over claims read through the service. The
# embed is a pure function of a grade, a card and a date, and the case
# worth pinning is a name longer than any card the catalog ships, which
# no fixture can produce without a second catalog build. This is the
# exception `test_colors.py` takes for the same reason.


@dataclass(frozen=True, slots=True)
class FakeCard:
    """Stands in for `Card` - the five reads a row makes."""

    name:         str
    expansion_id: str           = "base1"
    rarity:       CardRarity    = CardRarity.TCG_RARE
    supertype:    CardSupertype = CardSupertype.POKEMON
    energy:       CardEnergy    = CardEnergy.FIRE
    subtypes:     CardSubtypes  = CardSubtypes(0)


@dataclass(frozen=True, slots=True)
class FakeClaim:
    """Stands in for `GradingClaim` - its three rendered reads."""

    grade:       CopyGrade
    card:        FakeCard
    resolved_at: datetime


class WorstCaseIcons(FakeIcons):
    """
    Spells every icon in a row at the longest art in the registry.

    `config/icons/enums.yml` holds a rarity of twenty-nine characters
    and IDs of nineteen digits, which is the fifty-two character glyph
    the description budget has to survive four of a row.
    `FakeIcons` returns a placeholder a tenth that long, so a length
    test over it would pass on any layout.
    """

    WORST = "<:tcg_special_illustration_rare:1495580890879754252>"

    def get_grade(self, grade) -> str:
        return self.WORST

    def get_rarity(self, rarity) -> str:
        return self.WORST

    def get_card(self, supertype, energy, subtypes) -> str:
        return self.WORST

    def get_expansion(self, expansion_id: str) -> str:
        return self.WORST


# Longer than the longest name the catalog ships, which is the forty
# characters of "Blend Energy WaterLightningFightingMetal". The embed
# cuts at `NAME_WIDTH`, so a name over that renders identically and
# this stays true however long a future card's name is.
OVERLONG_NAME = "Charizard And Pikachu And Every Other Name In The Set"

CLAIM_DATE = datetime(2026, 10, 21, tzinfo=UTC)


def build_claims(
    count: int,
    name:  str       = "Pidgey",
    grade: CopyGrade = CopyGrade.NEAR_MINT,
) -> list[FakeClaim]:
    """One claim per row wanted, all at the same grade and date."""
    return [
        FakeClaim(
            grade       = grade,
            card        = FakeCard(name),
            resolved_at = CLAIM_DATE,
        )
        for _ in range(count)
    ]


def build_view(
    bot:       FakeBot,
    player_id: int,
    board:     GradingBoard,
) -> GradingView:
    """A view over a board, as the cog would open one."""
    return GradingView(player_id, bot.icons, bot.api.grading, board)


def build_embed(
    rows:   Sequence[FakeClaim],
    icons:  FakeIcons | None = None,
    claims: Sequence[FakeClaim] | None = None,
) -> GradingHistoryEmbed:
    """The embed over one page of rows, defaulting the log to them."""
    return GradingHistoryEmbed(
        icons  = icons if icons is not None else FakeIcons(),
        claims = claims if claims is not None else rows,
        rows   = rows,
    )


def rows_of(embed: Embed) -> list[str]:
    """Every rendered row of the one table, in render order."""
    _, _, table = (embed.description or "").partition(">>> ")
    return table.splitlines()


async def seed_claims(
    session:    AsyncSession,
    make_owned: MakeOwned,
    player_id:  int,
    count:      int,
) -> None:
    """
    Write `count` claimed submissions for a player, newest first.

    Straight into the table rather than through the service: a page
    of fourteen rows needs fifteen claims to prove it pages, and
    fifteen submissions through the service is fifteen debits for a
    test about a slice.
    """
    now = datetime.now(UTC)

    for index in range(count):
        copy = await make_owned(player_id)
        await persist(session, build_submission(
            player_id,
            copy.id,
            copy.print_id,
            status      = GradingStatus.CLAIMED,
            resolved_at = now - timedelta(minutes=index),
        ))


# ── The Table ─────────────────────────────────────────────────────────────

def test_the_rows_live_in_the_description_rather_than_in_fields() -> None:
    """
    One table, so a reader scans one column of names.

    The two inline fields this page used to carry split the order in
    half: a reader following newest-first had to reach the bottom of
    the left column and come back up to the top of the right.
    """
    embed = build_embed(build_claims(14))

    assert embed.fields        == []
    assert len(rows_of(embed)) == 14


def test_a_row_reads_grade_set_rarity_type_name_then_date() -> None:
    embed = build_embed(build_claims(1))
    row   = rows_of(embed)[0]

    order = [
        ":near_mint:",
        ":expansion.base1:",
        ":tcg_rare:",
        ":pokemon:",
        "Pidgey",
        "<t:",
    ]
    found = [row.find(part) for part in order]

    assert -1 not in found
    assert found == sorted(found)


def test_the_names_are_padded_to_the_longest_on_the_page() -> None:
    """
    One left edge for the dates, so the column reads as a column.

    Padded to the page rather than to `NAME_WIDTH`, so a history of
    short names does not carry twenty characters of spaces a row.
    """
    claims = [
        *build_claims(1, "Pidgey"),
        *build_claims(1, "Charizard"),
    ]
    embed = build_embed(claims)

    rendered = [
        row[row.index("`") + 1 : row.rindex("`")]
        for row in rows_of(embed)
    ]
    gutter = " " * GradingHistoryEmbed.EXTRA_PAD

    assert rendered == [f"Pidgey   {gutter}", f"Charizard{gutter}"]


def test_the_counts_are_of_every_claim_read_not_of_the_page() -> None:
    """
    `TransactionsEmbed`'s rule, and for the same reason.

    A total that moved as a reader turned pages would not be a total.
    """
    claims = build_claims(34)
    embed  = build_embed(claims[14:28], claims=claims)

    assert ":layers:"               in embed.description
    assert "**Total Grades: `34`**" in embed.description
    assert len(rows_of(embed)) == 14


def test_mint_and_above_count_as_elite_rather_than_premium() -> None:
    claims = [
        *build_claims(3, grade=CopyGrade.GEM_MINT),
        *build_claims(2, grade=CopyGrade.PRISTINE),
        *build_claims(7, grade=CopyGrade.MINT),
    ]
    embed = build_embed(claims)

    assert ":layers:"          in embed.description
    assert "**Elite: `12`**"   in embed.description
    assert "**Premium: `0`**"  in embed.description
    assert "**Standard: `0`**" in embed.description


# ── The Description Budget ──────────────────────────────────────────────────

def test_a_full_page_of_the_longest_rows_fits_the_description_limit() -> None:
    """
    The check the row arithmetic exists for.

    A full page of four fifty-two character glyphs a row, a Discord
    timestamp and a name longer than any the catalog ships. A
    description holds 4,096 characters and nothing truncates it for
    us: an overflowing description is a rejected message, not a
    clipped one.
    """
    embed = build_embed(
        build_claims(GradingHistoryPage.ROWS_PER_PAGE, OVERLONG_NAME),
        icons = WorstCaseIcons(),
    )

    assert len(embed.description) <= 4_096


def test_an_overlong_name_is_cut_rather_than_the_row_overflowing() -> None:
    """
    A name is the one part of a row that degrades legibly.

    A clipped timestamp or a clipped emoji ID both render as literal
    text, so the name is what gives way when a row runs long.
    """
    embed = build_embed(build_claims(1, OVERLONG_NAME))
    row   = rows_of(embed)[0]

    assert OVERLONG_NAME not in row
    assert "…" in row


# ── Pagination ────────────────────────────────────────────────────────────────

async def test_a_history_that_fits_on_one_page_shows_no_controls(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    view = build_view(bot, registered, await load_board(registered))
    page = GradingHistoryPage(view, bot.icons, build_claims(14))

    items = page.build_items()

    assert len(items) == 1
    assert isinstance(items[0], BackButton)


async def test_a_history_past_one_page_carries_the_three_controls(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    view = build_view(bot, registered, await load_board(registered))
    page = GradingHistoryPage(view, bot.icons, build_claims(15))

    items = page.build_items()

    assert len(items) == 4
    assert isinstance(items[0], BackButton)
    assert page.total_pages == 2


async def test_an_empty_history_renders_a_page_saying_so(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    """
    The History button is offered to a player with no claims.

    A button that vanishes when there is nothing behind it is a button
    whose absence has to be explained, so the page says what is
    missing instead.
    """
    view = build_view(bot, registered, await load_board(registered))
    page = GradingHistoryPage(view, bot.icons, [])

    embed = page.build_embed()

    assert page.total_pages == 1
    assert embed.fields     == []
    assert "Nothing graded yet" in embed.description


# ── Navigation ────────────────────────────────────────────────────────────────

async def test_the_history_screen_resolves_the_history_page(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    view = build_view(bot, registered, await load_board(registered))
    view._screen = GradingScreen.HISTORY

    assert isinstance(view._current_page(), GradingHistoryPage)


async def test_the_home_page_history_button_opens_the_history(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    board = await load_board(registered)
    view  = build_view(bot, registered, board)
    page  = GradingHomePage(view, bot.icons, board)

    history = [
        item for item in page.build_items()
        if getattr(item, "label", None) == "History"
    ]

    assert len(history) == 1
    assert history[0]._on_click == view.go_history


async def test_the_history_page_offers_one_way_back(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    view  = build_view(bot, registered, await load_board(registered))
    items = GradingHistoryPage(view, bot.icons, []).build_items()

    assert items[0]._on_click == view.go_home


async def test_going_home_from_the_history_leaves_the_page_at_zero(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
    load_board:  LoadBoard,
) -> None:
    view = build_view(bot, registered, await load_board(registered))

    await view.go_history(interaction)
    view._page = 4
    await view.go_home(interaction)

    assert view._screen is GradingScreen.HOME
    assert view._page   == 0


async def test_returning_to_the_history_lands_on_its_first_page(
    bot:         FakeBot,
    interaction: FakeInteraction,
    session:     AsyncSession,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    """
    A page number indexes one listing, and only the history pages.

    `BinderView`'s rule for the same shared field: a number left
    behind would index nothing on the three screens that do not page,
    and would put a returning reader on page three of a list they
    opened fresh.
    """
    await seed_claims(session, make_owned, registered, 41)

    view = build_view(bot, registered, await load_board(registered))

    await view.go_history(interaction)
    await view.set_page(interaction, 2)

    assert view._page == 2

    await view.go_home(interaction)
    await view.go_history(interaction)

    assert view._page == 0


async def test_the_guide_is_reachable_from_the_home_page_not_the_history(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
    load_board:  LoadBoard,
) -> None:
    """
    Four screens, one at a time, and Back always means the board.

    The guide's own Back calls `go_home`, so a player who reads the
    history, returns, and then opens the guide is put back on the
    board rather than on the list they came through.
    """
    view = build_view(bot, registered, await load_board(registered))

    await view.go_history(interaction)
    await view.go_home(interaction)
    await view.go_guide(interaction)

    assert view._screen is GradingScreen.GUIDE

    page = view._current_page()
    assert isinstance(page, GradingGuidePage)

    back = page.build_items()[0]
    assert back._on_click == view.go_home

    await back._on_click(interaction)

    assert view._screen is GradingScreen.HOME


async def test_opening_the_history_leaves_a_pending_quote_alone(
    bot:         FakeBot,
    interaction: FakeInteraction,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    """
    Only `go_home` drops a quote, and it says why.

    Nothing on the confirm screen opens the history, so this is a
    guard rather than a path a player can walk: moving the screen is
    all `go_history` does.
    """
    copy = await make_owned(registered)
    view = build_view(bot, registered, await load_board(registered))

    view._pending = await service.resolve(registered, copy.tag)

    await view.go_history(interaction)

    assert view._pending is not None


# ── Reading Once ──────────────────────────────────────────────────────────────

async def test_a_session_that_never_opens_the_history_reads_none(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
    load_board:  LoadBoard,
) -> None:
    """
    The board read is the one every invocation pays for.

    `_claims` staying None is the whole of the claim: the field is
    both the cache and the guard, so an unset one means no query was
    issued.
    """
    view = build_view(bot, registered, await load_board(registered))

    await view.refresh(interaction)
    await view.go_guide(interaction)
    await view.go_home(interaction)

    assert view._claims is None


async def test_turning_a_page_of_the_history_issues_no_second_read(
    bot:         FakeBot,
    interaction: FakeInteraction,
    session:     AsyncSession,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    """
    Asserted on the list's identity rather than on what it holds.

    `_load` replaces the object when it reads and leaves it alone
    otherwise, so the same instance surviving a page turn and a trip
    to the board is the whole of the claim.
    """
    await seed_claims(session, make_owned, registered, 21)

    view = build_view(bot, registered, await load_board(registered))

    await view.go_history(interaction)
    claims = view._claims

    assert claims is not None
    assert len(claims) == 21

    await view.set_page(interaction, 1)
    assert view._claims is claims

    await view.go_home(interaction)
    await view.go_history(interaction)
    assert view._claims is claims


async def test_a_claim_sends_the_history_back_for_a_fresh_read(
    bot:         FakeBot,
    interaction: FakeInteraction,
    service:     GradingService,
    submissions: GradingRepository,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    """
    The one action in a session that can make a read list wrong.

    A claim is what turns a `SUBMITTED` row into a `CLAIMED` one, so
    it clears the field rather than every visit paying for a reread.
    The claim is made from the board, which is where the slot select
    is: clearing the field on the history screen would be read back
    by the same render.
    """
    view = build_view(bot, registered, await load_board(registered))

    await view.go_history(interaction)

    assert view._claims == []

    await view.go_home(interaction)

    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)
    row  = await submissions.get_submission(registered, slot.submission.id)

    row.finishes_at = datetime.now(UTC) - timedelta(seconds=1)

    view._board = await service.load(registered)
    await view.act_on_slot(
        interaction,
        SlotAction(slot=view._board.slots[0]),
    )

    assert view._claims is None

    await view.go_history(interaction)

    assert view._claims is not None
    assert len(view._claims) == 1
    assert view._claims[0].card.name == "Pidgey"
