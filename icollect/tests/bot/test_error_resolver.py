"""
The one resolver, and the one handler over it.

`resolve_error_embed` replaced a copy of this dispatch in nine cogs, so
what matters here is coverage of the families rather than the wording of
any one refusal: an error family with no `case` turns a refusal into
"something went wrong", and a family claimed by the wrong arm words it
about the wrong player.

The wording of each payment refusal stays in
`cogs/payments/test_refusals.py`, and the layout every fixed refusal is
built from stays in `test_error_embeds.py`. Neither is repeated here.
"""
from __future__ import annotations

from discord import app_commands
import pytest

from bot.embeds import (
    AlreadyRegisteredEmbed,
    RegistrationClosedEmbed,
    RestorationClosedEmbed,
    FeatureDisabledEmbed,
    PoolUnavailableEmbed,
    CatalogNotFoundEmbed,
    RestoreRequiredEmbed,
    ChallengeFailedEmbed,
    PaymentRefusedEmbed,
    DeletionClosedEmbed,
    StatusMismatchEmbed,
    AccountBannedEmbed,
    NotRegisteredEmbed,
    AccessDeniedEmbed,
    RateLimitedEmbed,
    resolve_error_embed,
)
from bot.errors import (
    DrawFeatureDisabled,
    ChallengeFailed,
    NotAdminError,
)

from api.accounts import (
    RegistrationClosedError,
    RestorationClosedError,
    AlreadyRegisteredError,
    RestoreRequiredError,
    AccountStatusError,
    DeletionClosedError,
    AccountBannedError,
    NotRegisteredError,
    AccountStatus,
)
from api.payments import (
    RecipientUnavailableError,
    InsufficientFundsError,
    SelfPaymentError,
)
from api.content import CardNotFoundError
from api.draw import (
    DrawPoolInconsistencyError,
    DrawPoolUnavailable,
)
from lib.enums import Currency


# ── Doubles ───────────────────────────────────────────────────────────────────

class FakeAvatar:
    """Stands in for `discord.Asset` — the embeds read only the URL."""

    def __init__(self, url: str) -> None:
        self.url = url


class FakeUser:
    """
    Stands in for `discord.User`.

    Carries all four attributes the refusals touch, because this suite
    crosses families: the account embeds name `name` and thumbnail the
    avatar, and the payment embeds name `display_name`.
    """

    def __init__(self, id: int, name: str = "Tester") -> None:
        self.id             = id
        self.name           = name
        self.display_name   = name
        self.display_avatar = FakeAvatar(f"https://cdn.test/{id}.png")


class FakeIcons:
    """Stands in for `IconRegistry` — every embed only stringifies it."""

    def get_ui(self, name: str) -> str:
        return f":{name}:"

    def get(self, name: str) -> str:
        return f":{name}:"


@pytest.fixture
def icons() -> FakeIcons:
    return FakeIcons()


@pytest.fixture
def user() -> FakeUser:
    return FakeUser(500_001, name="Sender")


@pytest.fixture
def recipient() -> FakeUser:
    return FakeUser(500_002, name="Ash")


# ── Accounts ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("error", "embed_class"),
    [
        (NotRegisteredError(1),       NotRegisteredEmbed),
        (AlreadyRegisteredError(1),   AlreadyRegisteredEmbed),
        (RestoreRequiredError(1),     RestoreRequiredEmbed),
        (RegistrationClosedError(),   RegistrationClosedEmbed),
        (DeletionClosedError(),       DeletionClosedEmbed),
        (RestorationClosedError(),    RestorationClosedEmbed),
    ],
)
def test_each_account_error_resolves_to_its_own_embed(
    error:       Exception,
    embed_class: type,
    icons:       FakeIcons,
    user:        FakeUser,
) -> None:
    assert isinstance(resolve_error_embed(error, icons, user), embed_class)


def test_a_ban_resolves_to_the_ban_embed(
    icons: FakeIcons,
    user:  FakeUser,
) -> None:
    error = AccountBannedError(1, "cheating")
    embed = resolve_error_embed(error, icons, user)

    assert isinstance(embed, AccountBannedEmbed)


def test_the_ban_embed_shows_the_reason(
    icons: FakeIcons,
    user:  FakeUser,
) -> None:
    error = AccountBannedError(1, "cheating")
    embed = resolve_error_embed(error, icons, user)

    assert "cheating" in embed.description


def test_the_ban_embed_omits_an_unknown_reason(
    icons: FakeIcons,
    user:  FakeUser,
) -> None:
    # A check predicate that could not load the reason passes None, and
    # the embed must drop its reason block rather than print "None".
    embed = resolve_error_embed(AccountBannedError(1), icons, user)

    assert isinstance(embed, AccountBannedEmbed)
    assert "None" not in embed.description


def test_a_status_error_with_no_embed_of_its_own_still_resolves(
    icons: FakeIcons,
    user:  FakeUser,
) -> None:
    # Every concrete status error has its own case, so this arm is
    # reached only by a status added before its embed exists. It still
    # says more than a generic internal error: `.status` names it.
    class FutureStatusError(AccountStatusError):
        status = AccountStatus.ACTIVE

    error = FutureStatusError(1, "something new")
    embed = resolve_error_embed(error, icons, user)

    assert isinstance(embed, StatusMismatchEmbed)
    assert AccountStatus.ACTIVE.label in embed.description


def test_every_status_resolves_to_some_embed(
    icons: FakeIcons,
    user:  FakeUser,
) -> None:
    # No status can produce a silent failure: each maps to an error, and
    # every error maps to an embed.
    errors = {
        AccountStatus.NONE:    NotRegisteredError(1),
        AccountStatus.ACTIVE:  AlreadyRegisteredError(1),
        AccountStatus.DELETED: RestoreRequiredError(1),
        AccountStatus.BANNED:  AccountBannedError(1),
    }

    assert set(errors) == set(AccountStatus)
    for error in errors.values():
        assert resolve_error_embed(error, icons, user) is not None


# ── Which Player A Refusal Names ──────────────────────────────────────────────

def test_an_account_refusal_names_the_invoker_not_the_recipient(
    icons:     FakeIcons,
    user:      FakeUser,
    recipient: FakeUser,
) -> None:
    # `PaymentsService` checks the *sender's* status, so the embed for
    # one of its account errors is about the sender even though a
    # recipient was passed. The payments cog used to hand the recipient
    # in as the invoker, which told Ash that Ash's account was deleted.
    error = RestoreRequiredError(500_001)
    embed = resolve_error_embed(
        error,
        icons,
        user,
        recipient = recipient,
    )

    assert "Sender" in embed.description
    assert "Ash" not in embed.description
    assert embed.thumbnail.url == user.display_avatar.url


def test_a_payment_refusal_names_the_recipient(
    icons:     FakeIcons,
    user:      FakeUser,
    recipient: FakeUser,
) -> None:
    error = RecipientUnavailableError(500_002, AccountStatus.NONE)
    embed = resolve_error_embed(
        error,
        icons,
        user,
        recipient = recipient,
    )

    assert isinstance(embed, PaymentRefusedEmbed)
    assert "Ash" in embed.description


def test_a_payment_refusal_falls_back_to_the_invoker(
    icons: FakeIcons,
    user:  FakeUser,
) -> None:
    # A payment error that names nobody still has to resolve when no
    # recipient was passed, which is how every caller but `/pay`'s
    # submit reaches the resolver.
    error = SelfPaymentError()

    assert resolve_error_embed(error, icons, user) is not None


# ── The Other Families ────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("error", "embed_class"),
    [
        (DrawFeatureDisabled(),            FeatureDisabledEmbed),
        (DrawPoolUnavailable("p_main"),    PoolUnavailableEmbed),
        (ChallengeFailed(),                ChallengeFailedEmbed),
        (CardNotFoundError("c_missing"),   CatalogNotFoundEmbed),
        (NotAdminError(500_001),           AccessDeniedEmbed),
        (InsufficientFundsError(Currency.COIN, 200, 100),
                                           PaymentRefusedEmbed),
    ],
    ids = [
        "draw-disabled",
        "pool-empty",
        "challenge-failed",
        "card-missing",
        "not-admin",
        "funds",
    ],
)
def test_each_family_resolves_to_its_own_embed(
    error:       Exception,
    embed_class: type,
    icons:       FakeIcons,
    user:        FakeUser,
) -> None:
    # One case per family, because the family arm is what a tenth cog
    # would otherwise restate. The wording of each one is pinned where
    # that family's embeds are tested.
    embed = resolve_error_embed(error, icons, user)

    assert isinstance(embed, embed_class)


def test_a_cooldown_resolves_once_for_every_cog(
    icons: FakeIcons,
    user:  FakeUser,
) -> None:
    # Every cog had its own `CommandOnCooldown` arm. Left unmatched in
    # one of them, the interaction stayed "thinking" forever.
    error = app_commands.CommandOnCooldown(
        app_commands.Cooldown(1, 30.0),
        12.5,
    )
    embed = resolve_error_embed(error, icons, user)

    assert isinstance(embed, RateLimitedEmbed)
    assert "12.5" in embed.description


# ── What Is Not Claimed ───────────────────────────────────────────────────────

def test_an_unrelated_error_resolves_to_nothing(
    icons: FakeIcons,
    user:  FakeUser,
) -> None:
    # None is the answer "not ours" — the handler logs it and shows a
    # generic failure rather than burying a real bug under a refusal.
    assert resolve_error_embed(RuntimeError("boom"), icons, user) is None


def test_a_draw_error_with_no_player_wording_is_not_claimed(
    icons: FakeIcons,
    user:  FakeUser,
) -> None:
    # The family arm matches `DrawError`, so a subclass the draw helper
    # has no case for has to come back as None rather than as whatever
    # the arm happened to fall through to.
    error = DrawPoolInconsistencyError("p_main-001")

    assert resolve_error_embed(error, icons, user) is None
