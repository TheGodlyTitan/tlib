"""
The shared extension switch.

`bot.features` is what makes the admin panel's enable/disable control mean
the same thing in every extension. The behaviour worth pinning is not the
happy path — it is the three cases that are easy to get backwards: an
extension with no config section, a cog whose extension is off, and the
gate answering the interaction itself rather than raising.
"""
from __future__ import annotations

import pytest
from pydantic import BaseModel

from bot.features import (
    ExtensionGate,
    extension_name,
    extension_enabled,
    set_extension_enabled,
    toggleable_extensions,
)


# ── Doubles ───────────────────────────────────────────────────────────────────

class Section(BaseModel):
    enabled: bool


class Unswitched(BaseModel):
    guild_ids: list[int] = []


class Discord(BaseModel):
    """
    Stands in for `DiscordConfig` — the discovery walks `model_fields`.

    Every switch sits here, which is where the shipped config puts
    them: whether this client offers a command is a decision about
    this client rather than a rule a second client would honour.
    """

    accounts: Section
    commands: Unswitched
    draw:     Section


class Config(BaseModel):
    """Stands in for `ICollectConfig` — discovery walks `discord`."""

    discord: Discord


class Icons:
    def get_ui(self, name: str) -> str:
        return f":{name}:"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")


class Response:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def is_done(self) -> bool:
        return bool(self.sent)

    async def send_message(self, **kwargs) -> None:
        self.sent.append(kwargs)


class Client:
    def __init__(self, config: Config) -> None:
        self.app_config = config
        self.icons      = Icons()


class User:
    id   = 42
    name = "Tester"


class Interaction:
    def __init__(self, config: Config) -> None:
        self.client   = Client(config)
        self.user     = User()
        self.response = Response()
        self.command  = None


@pytest.fixture
def config() -> Config:
    return Config(
        discord = Discord(
            accounts = Section(enabled=False),
            commands = Unswitched(),
            draw     = Section(enabled=True),
        ),
    )


# ── Name Resolution ───────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("module", "expected"),
    [
        ("extensions.draw.commands",        "draw"),
        ("extensions.accounts",             "accounts"),
        ("extensions.admin.pages.menu",     "admin"),
        ("standalone",                      "standalone"),
        ("bot.cogs.draw.commands", "draw"),
    ],
)
def test_extension_name_reads_the_second_segment(module: str, expected: str) -> None:
    assert extension_name(module) == expected


# ── Lookup ────────────────────────────────────────────────────────────────────

def test_enabled_reads_the_sections_flag(config: Config) -> None:
    assert extension_enabled(config, "draw") is True
    assert extension_enabled(config, "accounts") is False


def test_missing_section_is_enabled(config: Config) -> None:
    """
    The stub has no `catalog` section at all. Absence of a switch is
    not a disabled switch — reading it as one would silently break
    every extension that never had a flag.
    """
    assert extension_enabled(config, "catalog") is True


def test_section_without_a_flag_is_enabled(config: Config) -> None:
    assert extension_enabled(config, "commands") is True


# ── Discovery ─────────────────────────────────────────────────────────────────

def test_discovery_finds_only_sections_with_a_flag(config: Config) -> None:
    assert toggleable_extensions(config) == {"accounts": False, "draw": True}


# ── Toggling ──────────────────────────────────────────────────────────────────

def test_toggle_writes_the_live_config(config: Config) -> None:
    assert set_extension_enabled(config, "draw", False) is True
    assert config.discord.draw.enabled is False
    assert toggleable_extensions(config)["draw"] is False


def test_toggle_refuses_an_extension_with_no_switch(config: Config) -> None:
    assert set_extension_enabled(config, "catalog", False) is False
    assert set_extension_enabled(config, "commands", False) is False


# ── Gate ──────────────────────────────────────────────────────────────────────

class DrawCog(ExtensionGate):
    __module__ = "extensions.draw.commands"


class AccountsCog(ExtensionGate):
    __module__ = "extensions.accounts.commands"


class CatalogCog(ExtensionGate):
    __module__ = "extensions.catalog.commands"


@pytest.mark.asyncio
async def test_gate_passes_an_enabled_extension(config: Config) -> None:
    interaction = Interaction(config)

    assert await DrawCog().interaction_check(interaction) is True
    assert interaction.response.sent == []


@pytest.mark.asyncio
async def test_gate_refuses_and_answers_a_disabled_extension(config: Config) -> None:
    """
    The gate must answer the interaction itself. It runs before `@defer`,
    so a raised error would reach a followup on an un-deferred interaction
    and be dropped — which is the bug the previous per-cog checks had.
    """
    interaction = Interaction(config)

    assert await AccountsCog().interaction_check(interaction) is False
    assert len(interaction.response.sent) == 1
    assert interaction.response.sent[0]["ephemeral"] is True
    assert "Accounts" in interaction.response.sent[0]["embed"].description


@pytest.mark.asyncio
async def test_gate_passes_an_extension_with_no_config(config: Config) -> None:
    interaction = Interaction(config)

    assert await CatalogCog().interaction_check(interaction) is True


@pytest.mark.asyncio
async def test_gate_follows_the_live_flag(config: Config) -> None:
    """A toggle takes effect on the next invocation, with no reload."""
    cog = DrawCog()

    assert await cog.interaction_check(Interaction(config)) is True

    set_extension_enabled(config, "draw", False)
    assert await cog.interaction_check(Interaction(config)) is False
