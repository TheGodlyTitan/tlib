from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

import pytest

if TYPE_CHECKING:
    from typing import Mapping


# A service that needs discord.py installed to be read is a service a
# second client cannot have, which is the whole reason this file
# exists.
ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "icollect" / "api"

# Every package under `api/`, enumerated from the directory rather than
# listed by hand, so a service promoted without joining this guard fails
# the count assertion below instead of going unchecked.
API_PACKAGES = sorted(
    f"api.{path.parent.name}"
    for path in API.glob("*/__init__.py")
)

# Below the service layer: Data, the floor, and the kernel.
FLOOR = [
    "lib",
    "errors",
    "utils.pydantic",
    "utils.logging",
    "database",
    "pools",
]

# Every service module the batched probe imports. Phase 7 left
# nothing to list by hand: `API_PACKAGES` is the whole service layer,
# and the three xfails this file carried through phases 2 to 7 all came
# off as their packages were promoted.
#
# `bot.admin` is deliberately absent. `OperationsService`'s three
# remaining tasks reload a cog, reload the emoji registry and wrap a
# pool dump in a `discord.File`, and `ProcessStats` reads the gateway.
# It is client code, not a service half waiting to be promoted, which
# is why it sits under `bot/` rather than in `api/`.
CLIENT_FREE = [
    *FLOOR,
    *API_PACKAGES,
    "api.core",
    "api.types",
]


# ── The Guard ─────────────────────────────────────────────────────────────────

# The service layer's full membership, as phase 7 leaves it. Written
# out rather than counted, so adding a package without joining this list
# fails with a readable diff instead of an integer.
PROMOTED = {
    "accounts",
    "achievements",
    "analytics",
    "collection",
    "content",
    "dailies",
    "draw",
    "economy",
    "grading",
    "leveling",
    "maintenance",
    "moderation",
    "payments",
    "profiles",
    "settings",
    "wishlist",
}


def test_every_api_package_is_covered_by_this_guard() -> None:
    # `API_PACKAGES` is globbed, so a promoted service joins the import
    # check automatically. This is the tripwire that says a package
    # arrived, so nothing lands unnoticed.
    present = {name.removeprefix("api.") for name in API_PACKAGES}

    assert present <= PROMOTED, present - PROMOTED


@pytest.mark.parametrize("module", CLIENT_FREE)
def test_the_module_imports_with_no_discord_in_sys_modules(
    module:        str,
    import_deltas: Mapping[str, list[str]],
) -> None:
    # Off the batched probe, which imports each of these into an
    # interpreter holding no `discord` and drops it again afterwards,
    # so what lands here is what this module pulled in itself.
    loaded = [
        key
        for key in import_deltas[module]
        if key == "discord" or key.startswith("discord.")
    ]

    assert loaded == [], (
        f"{module} loaded {len(loaded)} discord modules, first "
        f"{loaded[:3]}"
    )


# ── What The Base Move Must Not Have Broken ───────────────────────────────────

def test_each_status_refusal_is_both_its_domain_error_and_a_check_failure(
) -> None:
    # The one risk in dropping `CheckFailure` from `AccountStatusError`:
    # a predicate that stops raising a `CheckFailure` is routed by
    # discord.py as an unexpected error, so every account refusal in the
    # game would show the generic embed instead of its own.
    from discord.app_commands import CheckFailure

    from api.accounts.errors import (
        AlreadyRegisteredError,
        RestoreRequiredError,
        AccountBannedError,
        NotRegisteredError,
    )
    from bot.errors import (
        AlreadyRegistered,
        RestoreRequired,
        AccountBanned,
        NotRegistered,
    )

    pairs = [
        (NotRegistered,      NotRegisteredError),
        (AlreadyRegistered,  AlreadyRegisteredError),
        (RestoreRequired,    RestoreRequiredError),
        (AccountBanned,      AccountBannedError),
    ]

    for client_error, domain_error in pairs:
        assert issubclass(client_error, domain_error), client_error
        assert issubclass(client_error, CheckFailure), client_error


def test_the_domain_errors_carry_no_client_base() -> None:
    from discord.app_commands import CheckFailure

    from api.accounts.errors import AccountStatusError
    from api.draw import DrawPoolUnavailable

    assert not issubclass(AccountStatusError, CheckFailure)
    assert not issubclass(DrawPoolUnavailable, CheckFailure)


def test_the_status_refusals_keep_reporting_their_status() -> None:
    # `has_status` maps a status to the error and `resolve_error_embed`
    # maps it back, so the one-to-one correspondence the subclasses
    # inherit is what keeps a refusal pointed at its own embed.
    from api.accounts import AccountStatus
    from bot.errors import (
        AlreadyRegistered,
        RestoreRequired,
        AccountBanned,
        NotRegistered,
    )

    assert NotRegistered(1).status     is AccountStatus.NONE
    assert AlreadyRegistered(1).status is AccountStatus.ACTIVE
    assert RestoreRequired(1).status   is AccountStatus.DELETED
    assert AccountBanned(1).status     is AccountStatus.BANNED


def test_a_banned_refusal_still_carries_its_reason() -> None:
    from bot.errors import AccountBanned

    assert AccountBanned(1, "cheating").reason == "cheating"
    assert AccountBanned(1).reason is None
