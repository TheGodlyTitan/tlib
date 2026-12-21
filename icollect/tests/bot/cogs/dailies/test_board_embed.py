from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date

from api.dailies import DailyBoard
from bot.embeds.dailies import (
    UPCOMING,
    CLAIMED,
    MISSED,
    BLANK,
    TODAY,
    DailyBoardEmbed,
)

from .conftest import FakeIcons

if TYPE_CHECKING:
    from typing import Sequence


# The grid is a pure function of a `DailyBoard`, so this module builds
# the board rather than claiming its way to one: a month is a parameter
# here, where going through the service would make it whatever month
# the clock says.
#
# The week starts on Sunday, so February 2026, which starts on one,
# carries no leading padding at all. June 2026 starts on a Monday,
# which is one cell in: the 31st of May is the blank before its 1st.

MONDAY_START = date(2026, 6, 15)
SUNDAY_START = date(2026, 2, 15)

# The regional indicators, which are the emoji-width letters the
# header is spelled in.
INDICATORS = range(0x1F1E6, 0x1F200)


def build_board(today: date, **overrides) -> DailyBoard:
    """
    Build a `DailyBoard` for one day, overriding what a test names.

    Registered on the first of the month by default, so every day of it
    is a day the player could have claimed and the grid carries no
    blank the test did not ask for.

    Parameters
    ----------
    today : `date`
        The day the board was read on.
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `DailyBoard`
        The board to render.
    """
    fields = {
        "today":         today,
        "registered_on": today.replace(day=1),
    } | overrides

    return DailyBoard(**fields)


def grid(board: DailyBoard) -> list[str]:
    """
    The calendar rows of the rendered embed, glyphs only.

    Returns
    -------
    `list[str]`
        One string of seven glyphs per week, with the day-name header
        and every other line dropped.
    """
    embed = DailyBoardEmbed(FakeIcons(), board)
    glyphs = {CLAIMED, MISSED, TODAY, UPCOMING, BLANK}

    return [
        line.removeprefix("> ")
        for line in embed.description.splitlines()
        if line.startswith("> ") and line[2:3] in glyphs
    ]


def cells(rows: Sequence[str]) -> str:
    """Every glyph of every row, in reading order."""
    return "".join(rows)


# ── The Grid ──────────────────────────────────────────────────────────────────

def test_every_row_is_exactly_seven_glyphs_wide() -> None:
    for today in (MONDAY_START, SUNDAY_START, date(2026, 11, 15)):
        rows = grid(build_board(today))

        assert rows, f"expected a grid for {today}"
        assert {len(row) for row in rows} == {7}, today


def test_a_month_starting_on_a_sunday_has_no_leading_padding() -> None:
    rows = grid(build_board(SUNDAY_START))

    assert not rows[0].startswith(BLANK)


def test_a_month_starting_on_a_monday_pads_one_day_before_the_first() -> None:
    # The column the padding lands in is what the week start decides,
    # so this is the guard that Sunday is still the first column.
    rows = grid(build_board(MONDAY_START))

    assert rows[0][0] == BLANK
    assert rows[0][1] != BLANK


def test_the_grid_covers_every_day_of_the_month() -> None:
    # Thirty days in June, and the padding either end is what makes the
    # rows a multiple of seven.
    rows = grid(build_board(MONDAY_START))

    assert cells(rows).count(BLANK) == len(cells(rows)) - 30


# ── The Header ────────────────────────────────────────────────────────────────

def test_the_header_is_one_emoji_per_column() -> None:
    # The columns line up because the header is drawn in glyphs of the
    # same width as the squares under it, which only holds while it is
    # seven of them: a text header, or an eighth cell, is the drift
    # this guards.
    header = DailyBoardEmbed.HEADERS.split("\N{WORD JOINER}")

    assert len(header) == 7
    assert all(ord(cell) in INDICATORS for cell in header)


def test_the_header_sits_on_a_line_of_its_own_above_the_grid() -> None:
    embed = DailyBoardEmbed(FakeIcons(), build_board(MONDAY_START))
    lines = embed.description.splitlines()

    header = lines.index(f"> {DailyBoardEmbed.HEADERS}")

    # Plain `> `, not `-# `: subtext renders an emoji smaller, which
    # would shrink the header away from the row it labels.
    assert lines[header + 1][2:3] in {CLAIMED, MISSED, TODAY, UPCOMING, BLANK}


# ── Today ─────────────────────────────────────────────────────────────────────

def test_today_is_yellow_while_it_is_unclaimed() -> None:
    today = MONDAY_START
    rows  = grid(build_board(today))

    # The 15th of June 2026 is a Monday, which is the third row's
    # second column.
    assert rows[2][1] == TODAY


def test_today_is_green_once_it_is_claimed() -> None:
    today = MONDAY_START
    rows  = grid(build_board(today, claimed_days=frozenset({today})))

    assert rows[2][1] == CLAIMED


# ── Claimed, Missed And Upcoming ──────────────────────────────────────────────

def test_a_claimed_day_is_green() -> None:
    today = MONDAY_START
    rows  = grid(build_board(today, claimed_days=frozenset({
        date(2026, 6, 1),
    })))

    assert rows[0][1] == CLAIMED


def test_an_unclaimed_day_behind_today_is_red() -> None:
    rows = grid(build_board(MONDAY_START))

    assert rows[0][1] == MISSED


def test_a_day_ahead_of_today_is_white() -> None:
    today = MONDAY_START
    rows  = grid(build_board(today))

    # The 16th, one cell right of today.
    assert rows[2][2] == UPCOMING


# ── Before Registration ───────────────────────────────────────────────────────

def test_a_day_before_registration_is_blank_rather_than_missed() -> None:
    # Nothing could have been claimed before the account existed, so
    # the day carries the glyph that means nothing happened and nothing
    # could have.
    today = MONDAY_START
    rows  = grid(build_board(today, registered_on=date(2026, 6, 10)))

    # The second row is the 7th to the 13th: the 9th is before
    # registration and the 10th is the day of it.
    assert rows[0][1] == BLANK
    assert rows[1][2] == BLANK
    assert rows[1][3] == MISSED


def test_a_claim_before_registration_still_renders_as_claimed() -> None:
    # A row the log holds outranks the registration date: the claim
    # happened, whatever the account's timestamp says.
    today = MONDAY_START
    rows  = grid(build_board(
        today,
        registered_on = date(2026, 6, 10),
        claimed_days  = frozenset({date(2026, 6, 2)}),
    ))

    assert rows[0][2] == CLAIMED


# ── The Rest Of The Embed ─────────────────────────────────────────────────────

def test_the_board_names_no_reward_figure() -> None:
    # Reward secrecy is a property of `DailyBoard`, which has no field
    # able to hold a figure. This is the guard that the embed does not
    # grow one from somewhere else.
    board = build_board(MONDAY_START, total=47, streak=6, month_claims=12)
    embed = DailyBoardEmbed(FakeIcons(), board)

    assert "XP" not in embed.description
    assert "Coin" not in embed.description


def test_the_board_counts_the_claims_and_the_run() -> None:
    board = build_board(MONDAY_START, total=47, streak=6)
    embed = DailyBoardEmbed(FakeIcons(), board)

    assert "**Total Claimed:** `47`"  in embed.description
    assert "**Current Streak:** `6`"  in embed.description


def test_the_board_names_the_longest_run_beside_the_current_one() -> None:
    # The two differ for any player who has ever missed a day, and a
    # board reporting one number for both would be the drift this
    # guards.
    board = build_board(MONDAY_START, streak=6, longest_streak=31)
    embed = DailyBoardEmbed(FakeIcons(), board)

    assert "**Current Streak:** `6`"   in embed.description
    assert "**Longest Streak:** `31`"  in embed.description


def test_the_board_names_the_next_milestone_without_its_reward() -> None:
    board = build_board(
        MONDAY_START,
        month_claims = 12,
        milestones   = (5, 10, 15),
    )
    embed = DailyBoardEmbed(FakeIcons(), board)

    assert "**Next Milestone:** `15`" in embed.description


def test_a_month_past_every_milestone_says_so() -> None:
    board = build_board(
        MONDAY_START,
        month_claims = 20,
        milestones   = (5, 10, 15),
    )
    embed = DailyBoardEmbed(FakeIcons(), board)

    assert "**Next Milestone:** `All reached`" in embed.description


def test_an_unclaimed_board_says_the_claim_is_ready() -> None:
    embed = DailyBoardEmbed(FakeIcons(), build_board(MONDAY_START))

    assert "**Next Claim:** **`Now`**" in embed.description


def test_a_claimed_board_times_the_next_claim_at_the_next_midnight() -> None:
    # `format_dt` renders a Discord timestamp token, which the client
    # resolves in the viewer's own zone. Midnight UTC after the claimed
    # day is the instant it carries.
    today = MONDAY_START
    board = build_board(today, claimed_days=frozenset({today}))
    embed = DailyBoardEmbed(FakeIcons(), board)

    midnight = 1_781_568_000  # 2026-06-16 00:00:00 UTC

    assert f"<t:{midnight}:R>" in embed.description
