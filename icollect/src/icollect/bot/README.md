# Bot

The Discord layer. Owns the client, the extension loader, the command syncer,
the emoji registry, and the shared embeds and UI primitives every extension
builds on.

```python
bot = BotClient(config.bot, api, report)
await bot.start()
```

## The client is handed everything, and loads nothing

`BotClient` takes its own `BotConfig` plus an `iCollectAPI`, which carries the root
config, the database and the pool manager. It reads no environment variables
and opens no config files, which is what keeps `__main__.startup` the only
place the boot order lives.

`bot.db`, `bot.pools` and `bot.app_config` are forwarding properties onto that
API, so every call site reads the same way it always did. `pools` also forwards
its setter, which is what an admin pool rebuild assigns through; a catalog
rebuild publishes through `bot.api.content()` instead.

Content has no forwarding property at all. Every reader opens
`bot.api.content()` where the read happens, the same way it opens any other
service.

`setup_hook` then runs three steps in order, and each depends on the one before:
extensions load, icons load, commands sync. Extensions load first because a
loaded extension's `setup(bot)` may call `bot.icons.register()` for its own
icon domain, and that registration has to exist before the one
`IconRegistry.load` call that reads it. `IconRegistry.load` states its own
constraint, that it must run before any command is available, and the third
step is structural: the tree cannot sync commands no cog has registered yet.

## The catalog and the pools are replaced, so never capture them

The admin operations panel rebuilds the catalog from the database and the pools
from that catalog without a restart. It publishes the new catalog through the
API and replaces `bot.pools` outright.

Read both at the point of use. A cog that stores `self._catalog` off an opened
`ContentService` in its `__init__` keeps serving the pre-rebuild catalog for
the life of the process, and `DrawRoller` will eventually raise
`DrawPoolInconsistencyError` when a pool resolves a print the live catalog no
longer has. A `ContentService` opened where the read happens always answers off
the catalog serving now.

`app_config.extensions` is the same object for the opposite reason: the
extension controls panel mutates it in place so a toggle takes effect
immediately, so a cog holding its own config section is holding the live one.

## `get_service` owns the transaction

```python
async with bot.get_service(AccountService) as service:
    await service.register(player_id)
```

A fresh session per block, committed on clean exit and rolled back on any
exception. Nothing inside a service commits for itself, which is what makes a
multi-step action atomic without every service knowing about every other.

The body lives on `iCollectAPI.get_service` and this is a one-line forward to it.
The transaction reads nothing but the database, so a Discord client was never
the right owner: a second client, and a test, open the same one without
standing in for a gateway.

The convention it depends on: a service takes `session` as its first positional
argument, and everything else as keyword arguments forwarded through `**kwargs`.

## Extensions are discovered, not registered

Any immediate subpackage of a configured package that exposes
`async def setup(bot)` is an extension. `ExtensionLoader` walks the packages
named in `config/discord/bot.yml`, skips `excluded`, loads `load_first` in the
order given, then everything else in discovery order.

A package that looks like an extension but is not quite one, a missing `setup`
or a non-async one, gets a warning rather than a silent skip. A load that
raises is logged and skipped, so one broken extension cannot stop the bot
coming up.

Nothing validates that a configured package exists at load time. That failure
is left to discovery, where the message names the package.

## Two error paths, and the tree is what connects them

A cog that defines `cog_app_command_error` handles its own errors and the client
never sees them. Everything else reaches `BotClient.on_app_command_error`, which
logs with traceback and shows `InternalErrorEmbed`.

That last-resort handler is only reachable because `ICollectTree` forwards to
it. `on_app_command_error` reads like a discord.py event but the library
dispatches no such thing, so before the custom tree existed nothing called it
and an unexpected failure left the user with a spinner. `CommandTree.on_error`
is the real hook.

The tree returns early for a command whose cog already has a handler, matching
the library's own default. Without that, one interaction would get two replies.

`on_app_command_completion` logs every successful command with its invocation
parameters, at DEBUG, for every cog at once. Per-cog invocation logging is
redundant with it.

`errors.py` holds the refusals that need a client base. `NotRegistered`,
`AlreadyRegistered`, `RestoreRequired` and `AccountBanned` each pair their
`icollect.api.accounts.errors` domain class with `CheckFailure`, because a check
predicate has to raise something discord.py routes as a refusal and the
service layer must not import discord.py to say so. `status_error` picks the
right one. Nothing matches on these: `resolve_error_embed` matches the domain
class each inherits, so a service raising the plain error from a command body
reaches the same embed. `DrawFeatureDisabled` and `ChallengeFailed` sit here
for the same reason.

## `respond` picks the call, because the caller cannot know

```python
await respond(interaction, embed=SomeEmbed(bot.icons))
```

`followup.send` is only valid once an interaction has been deferred or replied
to, and cog `interaction_check`s run *before* `@defer`: discord.py evaluates
`Cog.interaction_check` ahead of a command's own checks. A refusal raised there
used to reach a followup on an interaction Discord had never been told about,
and the message was dropped silently.

`respond` reads the interaction's own state and picks the right call, so a
refusal can be reported from anywhere in the lifecycle.

## `ExtensionGate` answers rather than raising

```python
class DrawCommands(ExtensionGate, commands.GroupCog, group_name="draw"):
```

Mixed in ahead of the cog base, its `interaction_check` runs in front of every
command in that cog and refuses while the extension's `enabled` switch is off.

One shared gate rather than a check per extension, because each extension
previously answered the question its own way and one previously did not ask at
all, so an admin toggle took effect in some and not others.

It answers the interaction itself and returns False rather than raising.
Raising would hand the refusal to whichever handler the cog happens to have,
and a cog that returns `None` for unrecognised errors would swallow it.
discord.py then raises a plain `CheckFailure` that no handler needs to
recognise, because the user has already been told.

A cog needing its own `interaction_check` must call
`await super().interaction_check(interaction)` and respect a False.

The switches themselves are discovered from the config object: any config
section with an `enabled` field appears in `toggleable_extensions` without being
registered anywhere. Absence means on, in both directions. An extension with no
config section, or a section with no `enabled` field, passes the gate.

## Icons are enum-keyed where the domain is closed, free-text where it isn't

A closed domain (card rarity, Poké Ball, series category, ...) is registered
with `IconRegistry.register()` against an enum and read back keyed by the
enum member itself, as `get_rarity(CardRarity.TCG_RARE_HOLO)` does, never a string
rebuilt from it. Anything with no closed membership (a generic UI icon) lives
in one flat free-text store, one namespace per file stem under
`config/icons/` (`ui.settings`, `expansion.base1`), read through `get_ui()`
or `get()`.

A registered domain is `"exhaustive"` (every member must resolve) or
`"opt_in"` (an unlisted member is simply not part of the domain, not a gap).
An exhaustive domain tells apart two kinds of gap rather than collapsing
them: an explicit `null`, or an id the Discord API no longer recognises, is a
known placeholder; a member with no entry at all is unaccounted for.
`IconsConfig.on_missing` (`"raise"` or `"warn"`) decides which of the two
fails the load.

The fallback emoji is resolved from `IconConfig.fallback_id` against the
bot's application emojis rather than from a file, and loading always fails
outright if it is missing, regardless of `on_missing`. Every other gap
depends on it, so a broken fallback would otherwise turn every later gap into
a silent failure.

A `[emoji_id, count]` list value renders the same emoji several times, which is
how Pocket rarity diamonds work.

An extension registers its own closed enum from its own `setup(bot)`, the
same place it registers its cog, and never needs `bot/icons.py` or
`config/icons/` to change. A reload (`OperationsService.rebuild_icons`)
replaces `IconRegistry`'s internal stores in place rather than the object
itself, unlike the `content`/`pools` swap below. A cog that captured
`bot.icons` once still sees a reload's results.

## Pages build, views navigate

`bot.ui.Page` has two methods, `build_embed` and `build_items`, and no state.
A page is constructed fresh on every render from the view's current state and
performs no navigation. The view owns state and transitions; the page is a pure
function of them.

That split is what lets `catalog` open one view at any depth in its hierarchy
and lets `admin` rebuild a panel after a toggle without re-running its data
loads.

A page hands over the view method it means. A component takes its handler as
`on_click` or `on_submit`, and the view method it reports to already has that
signature, so the page passes the bound method rather than wrapping it:

```python
BackButton(icons=self._icons, on_click=self._view.go_catalog_menu)
```

Twenty-five page methods existed only to make that call for one component
each. A method here earns its place by transforming the payload, turning a
holding into the catalog print behind it or substituting the query a search
opened with. `tests/bot/ui/test_forwarding.py` reads every page for the
difference.

## One way to put a view on screen

`PagedView.show_page` answers the interaction, loads, renders, and edits, in
that order:

```python
await self._defer(interaction)   # answer first: three seconds
await self._load()               # the subclass's query, if it has one
page = self._current_page()      # then clear the items and add the page's
await interaction.edit_original_response(embed=..., view=self)
```

The answer comes first because Discord allows three seconds for one and a
query, an aggregate or a content resync can take longer. Seven methods across
`catalog` and `binder` used to load and then answer, which worked only because
the queries were fast. `_load` is reached on every render, page turns
included, so a subclass whose load is a query guards it against its own state:
`BinderView` reads a flag its level transitions set, and `CatalogView` one its
finder navigations set. A write is not a load and does not belong there; the
settings menu and the admin panel's actions call `_defer` themselves, write,
and then render.

**Whoever opens a view decides which message it lives on, through how they
defer.** `show_page` only ever edits. A bare `defer` from a component edits the
message the component sat on; `defer(ephemeral=True)` opens a new ephemeral
message and the render edits that instead, which is how the profile's select
opens a binder beside the profile rather than over it. A cog whose command
already carries `@defer(ephemeral=True)` needs nothing further.

This replaced four spellings of the same operation: `PagedView.show_page`
branching on `is_done()`, `AdminView.show_page` branching on that plus a
`_sent` flag, a `_show` on `settings` and `wishlist` that only edited, and
those two cogs sending the view's first copy themselves through `respond`.
`_render`, `_rebuild` and `_show` are gone with them. The names now are
`show_page` to put it on screen, `_current_page` to resolve one, `_load` to
fetch what it reads, and `build_embed` and `build_items` on the page. `draw`
and `challenge` keep `get_embed`: neither has pages, and a draw's result is a
file attachment rather than an embed alone.

## `BaseView` and `BaseModal` answer a failure

`ui.View.on_error` and `ui.Modal.on_error` log to the library's own logger and
return, which leaves the interaction unanswered and the player looking at
"This interaction failed". Every view extends `BaseView` and every modal
extends `BaseModal`, which route the error through
`handler.resolve_response_embed` and send it with `respond`, so a refusal is
worded identically whether it arrived by command or by button.

`BaseView.on_timeout` disables every component and edits them onto the message
`show_page` kept. Seven views had no timeout handler at all, and the one that
did set `disabled` in memory without putting it on screen.

## Config

`bot.yml` covers the client, command sync, extension discovery and icons.
Per-extension settings are a sibling domain, not part of `bot.yml`'s data:
the `extensions:` block in `icollect.yml` composes into `ICollectConfig`'s
own `extensions` field, which is why an extension reads its own config as
`bot.app_config.extensions.draw` rather than through `bot.config`. Keeping
the two apart is what lets `BotConfig` stay ignorant of `DrawCogConfig`,
`AccountsConfig` and `AdminConfig` — composing those into `bot.config`
directly would mean the Discord client layer importing every extension
package it loads.

Command sync runs in a fixed order: `clear_stale` first if set, then each
`guild_ids` entry, then a global sync if `global_sync`. Guild sync propagates
near-instantly and is the development path; `clear_stale` exists to remove
global registrations left behind by a previous run with different settings.

The token comes from `ICOLLECT_DISCORD_TOKEN` in the environment and never from YAML.

## Tests

`tests/bot/` pins the client's own behaviour and the UI layer's
contracts:

| test | pins |
| --- | --- |
| `test_features.py` | switch discovery, `extension_enabled`, and that the gate answers |
| `test_tree.py` | that an unhandled error reaches the client and a handled one does not |
| `test_extension_import_cycle.py` | no `icollect.bot.cogs` module imports the `icollect.bot` package root at module level |
| `ui/test_failures.py` | that a failed component and a failed submission are answered, and that every view and modal extends a base that answers |
| `ui/test_rendering.py` | the answer-load-render-edit order, that a page reaches the screen by an edit rather than a send, and that an expired view puts its disabled controls on the message |
| `ui/test_forwarding.py` | that no page method only relays an interaction to its view |
| `ui/test_shadowing.py` | that no view or page assigns a field over one of its own methods |

`BotClient` itself, `ExtensionLoader`, `CommandSyncer` and `IconRegistry` are
untested. `respond` has no module of its own either, though
`ui/test_failures.py` drives both of its branches on the way to checking what a
failed component answers with. Its own case is still worth pinning: the
lifecycle bug it exists for is easy to regress and invisible when it breaks.

## Gaps

Several symbols here are unused by anything live:

- `ComingSoonEmbed`, `UnderMaintenanceEmbed` and `CommandDisabledEmbed`.

`NotBotOwner` and `decorators.is_owner` which raised it are gone, deleted
alongside the account status bases in phase 2. The one live owner check,
`draw`'s cooldown bypass, calls discord.py's `bot.is_owner` directly. The
shadowed `NotRegisteredError` this section used to list no longer exists
either, and neither does `PageClosedEmbed`, whose module is zero bytes.
