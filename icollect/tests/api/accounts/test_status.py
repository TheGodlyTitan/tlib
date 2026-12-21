from __future__ import annotations

import pytest

from api.accounts import AccountStatus
from api.accounts.errors import (
    AlreadyRegisteredError,
    RestoreRequiredError,
    AccountStatusError,
    AccountBannedError,
    NotRegisteredError,
)


# ── Members ───────────────────────────────────────────────────────────────────

def test_the_four_states_are_exhaustive() -> None:
    assert set(AccountStatus) == {
        AccountStatus.NONE,
        AccountStatus.ACTIVE,
        AccountStatus.DELETED,
        AccountStatus.BANNED,
    }


def test_values_are_lowercase_slugs() -> None:
    # A StrEnum with `auto()`, so the member name lowercased.
    assert AccountStatus.BANNED == "banned"
    assert AccountStatus.NONE == "none"


@pytest.mark.parametrize(
    ("status", "label"),
    [
        (AccountStatus.NONE,    "None"),
        (AccountStatus.ACTIVE,  "Active"),
        (AccountStatus.DELETED, "Deleted"),
        (AccountStatus.BANNED,  "Banned"),
    ],
)
def test_labels_are_display_ready(status: AccountStatus, label: str) -> None:
    # StatusMismatchEmbed renders this directly, so it has to read as prose.
    assert status.label == label


# ── Predicates ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (AccountStatus.ACTIVE,  True),
        (AccountStatus.DELETED, True),
        (AccountStatus.NONE,    False),
        (AccountStatus.BANNED,  False),
    ],
)
def test_is_registered_covers_active_and_deleted(
    status:   AccountStatus,
    expected: bool,
) -> None:
    # BANNED says nothing either way about the player row, so it is not
    # claimed here — the service looks when it has to.
    assert status.is_registered is expected


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (AccountStatus.ACTIVE,  True),
        (AccountStatus.DELETED, False),
        (AccountStatus.NONE,    False),
        (AccountStatus.BANNED,  False),
    ],
)
def test_only_active_can_play(status: AccountStatus, expected: bool) -> None:
    assert status.can_play is expected


# ── Error Correspondence ──────────────────────────────────────────────────────

def test_every_status_has_an_error_that_reports_it() -> None:
    # The one-to-one correspondence `has_status` and the error resolver both
    # rely on. A new status without an error would fall through the resolver
    # to a generic embed.
    reported = {
        error.status
        for error in (
            NotRegisteredError,
            AlreadyRegisteredError,
            RestoreRequiredError,
            AccountBannedError,
        )
    }

    assert reported == set(AccountStatus)


@pytest.mark.parametrize(
    "error_class",
    [
        NotRegisteredError,
        AlreadyRegisteredError,
        RestoreRequiredError,
        AccountBannedError,
    ],
)
def test_status_errors_carry_the_player_id(error_class) -> None:
    error = error_class(500_001)

    assert error.player_id == 500_001
    assert isinstance(error, AccountStatusError)


def test_status_errors_are_not_check_failures() -> None:
    # Inverted deliberately. This base was the only `discord` import in
    # the package, and four services import `api.accounts`, so it
    # was what made six of ten service modules need discord.py installed
    # to be read. The base lives on the `bot.errors` subclasses
    # a check predicate raises; `tests/test_api_is_client_free.py`
    # holds both halves of that split.
    from discord import app_commands

    assert not issubclass(AccountStatusError, app_commands.CheckFailure)


def test_a_ban_error_can_carry_its_reason() -> None:
    assert AccountBannedError(1, "cheating").reason == "cheating"


def test_a_ban_errors_reason_defaults_to_none() -> None:
    # None means "banned, reason not loaded" — a gate that only asked
    # whether the ID is banned has none to hand over.
    assert AccountBannedError(1).reason is None
