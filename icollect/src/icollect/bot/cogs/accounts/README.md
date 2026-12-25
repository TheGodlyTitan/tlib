---
name: accounts
version: 3.0
description: >
  The Discord half of accounts: /start, /restore, the deletion confirmation,
  and the retention sweep. The checks every other feature gates on are
  icollect.bot.checks; the lifecycle itself is icollect.api.accounts.

dependencies:
  extensions: []
  infrastructure:
    - accounts
    - database
    
commands:
  - name: /start
    description: Register a new account, or restore a deleted one
  - name: /restore
    description: Restore a deleted account

tasks:
  - name: auto_purge
    description: Permanently remove deleted accounts after the retention period

events: []

checks:
  - name: is_registered
    signature: is_registered
    description: Require an ACTIVE account
  - name: has_status
    signature: has_status(*allowed)
    description: Require one of the specified account statuses

api:

  - name: AccountsConfig
    type: pydantic.BaseModel
    description: Extension configuration exposed through bot.app_config.extensions.accounts

  - name: AccountCommands.open_delete
    type: function
    signature: open_delete(interaction)
    description: >
      Opens the delete confirmation, for the settings menu's button.
      Reached through bot.get_cog("accounts"), not imported

# Discord code, so it is not on the package root: anything re-exported
# there is paid for by every importer of this package, and the error
# resolver alone pulls twelve embeds and the icon registry. Import each
# from the module named below.
leaf_api:

  - name: is_registered
    module: icollect.bot.checks
    type: function
    signature: is_registered()
    description: App command check requiring an ACTIVE account

  - name: has_status
    module: icollect.bot.checks
    type: function
    signature: has_status(*allowed)
    description: App command check requiring one of the specified statuses

  - name: resolve_status
    module: icollect.bot.checks
    type: function
    signature: resolve_status(bot, player_id)
    description: Cache-first status lookup, for an entry point that is not a command

  - name: status_error
    module: icollect.bot.checks
    type: function
    signature: status_error(interaction, status)
    description: The error a failed status should raise, returned unraised

  - name: resolve_error_embed
    module: icollect.bot.cogs.accounts.error_resolver
    type: function
    signature: resolve_error_embed(error, icons, user)
    description: Words an account refusal

# Moved to icollect/api/accounts/ so five extensions can reach the lifecycle
# without loading a cog. See that package's README.
moved_api:
  - AccountStatus
  - AccountService
  - StatusCache
  - StatusCacheConfig
  - PurgeReport
  - status_cache
  - AccountError and its subclasses

config:
  file: config/extensions/accounts.yml
---

# iCollect Accounts


## The status seam

`AccountStatus` has four members and they are mutually exclusive readings of
one Discord ID:

| status | meaning |
| --- | --- |
| `NONE` | never registered |
| `ACTIVE` | registered, not deleted, not banned — the only state that plays |
| `DELETED` | soft-deleted and restorable |
| `BANNED` | barred, whatever the account behind the ID |

`AccountService.get_status` resolves them in a fixed order, and **ban wins**.
A ban is recorded against a Discord ID with no foreign key to `players`, so
it holds whether the account is active, deleted, or was never created — which
is how a pre-emptive ban works, and why purging an account cannot launder one.

Every guard in this extension is expressed as a check on that one answer
rather than as its own lookup. That is what keeps the four states exclusive
in practice as well as in the enum, and it is why bans are issued *through*
this service: a ban changes what `get_status` returns, so it has to
invalidate the same cache every other transition does.

## Two deletes

**`unregister`** soft-deletes. The account becomes invisible; everything it
owns stays exactly where it was, so `/restore` is a one-column write rather
than a reconstruction.

**`purge`** hard-deletes. The row goes and the database cascades the player's
copies, balances, level and pity with it, irreversibly.

`purge` accepts an ACTIVE account as well as a DELETED one, because it serves
two callers with the same requirement: the retention sweep purges accounts
already DELETED, and `deletion.purge_mode` purges an ACTIVE one outright.
Refusing the ACTIVE case makes purge_mode unimplementable — which is exactly
what it was in v1.

**What outlives a purge**: draw history, because a draw happened whether or
not the account still exists; and ban records, for the reason above.

## The status cache

Every command in every extension is gated on an account check, and each one
used to open its own session to ask the same question about the same player.
`StatusCache` answers from memory instead.

Correctness rests on one rule: **every write that can change a status
invalidates it.** The service does that on register, restore, unregister,
purge, every `force_*`, and ban/unban. A status changed outside the service —
a hand-edited row — stays wrong until its TTL expires, which is what the TTL
is for.

`resolve_status` consults the cache *before* opening a session, which is the
whole point: `bot.get_service` opens a connection and commits on exit, so a
check that reached the service first would pay for one even on a hit.

The cache is process-local and starts empty on boot. One bot, one answer per
player; a sharded bot shares one process, and a genuinely multi-process
deployment wants an external cache and a different design.

## Deleting is a button, and a typed word

There is no delete command. The settings menu carries the Delete Account
button and hands the click to `open_delete`, which resolves this cog by name
rather than importing it, the same shape `profile.open_profile` offers the
other way. The confirmation, the guards, the embeds and the config switch all
stay here.

`open_delete` repeats both of the guards a command carried as decorators: a
button callback runs through no checks at all, so `deletion.enabled` and the
player's own status are read in the body and refused with the embed any other
refusal would have shown. The service re-validates status in its own
transaction regardless.

Confirmation is `DeleteAccountModal`, which only goes ahead when the player
types `DELETE`, matched exactly apart from case and surrounding space. The
same gesture `admin.DeleteModal` uses, and for the same reason: a word cannot
be produced by pressing one button twice. Under `deletion.purge_mode` the
field says the account cannot be restored, because that is the screen the
player decides on.

A confirmed deletion renders over the menu the button sat on and clears its
components, since every control there now belongs to an account that no
longer exists. A confirmation that does not match answers separately and
leaves the menu alone.

## Retention

Deleting starts a clock the player chose to start. `auto_purge` honours the
deadline `AccountDeletedEmbed` already promised them.

The sweep runs even when the module's master switch is off: retention is not
a player-facing action, and turning accounts off must not quietly stop acting
on deletion requests already made.

Each account is purged in its own session, so one failure rolls back only
that account. `max_failures` abandons a sweep that keeps failing — usually it
is failing for one reason, and grinding through a large batch to rediscover
that fills the log without purging anything. `PurgeReport` distinguishes
"these three failed" from "these three failed and we stopped looking".

## Errors

Two families, one resolver.

**Availability** — the action is switched off in config, regardless of who
asked: `RegistrationClosedError`, `DeletionClosedError`,
`RestorationClosedError`. Raised from a command body, so they arrive wrapped
in `CommandInvokeError`.

**Status** — `AccountStatusError` subclasses, one per `AccountStatus`, each
exposing `.status`. That one-to-one correspondence is load-bearing:
`has_status` maps the status it found to the error to raise, and
`resolve_error_embed` maps the error back to the embed. Adding a status means
adding an error, or the resolver falls through to `StatusMismatchEmbed`.

`AccountBannedError` carries the ban reason where the raiser could load it,
so `AccountBannedEmbed` can tell the player *why*. A check predicate loads it
on the refusal path only — and degrades to `None` if that lookup fails,
because a refusal that cannot explain itself is still a refusal.

`cog_app_command_error` **always** answers. Once a cog defines it, discord.py
treats every error from its commands as handled and never reaches a bot-level
handler, so an unrecognised error left unanswered leaves the interaction
showing "thinking…" forever.

## Config

`enabled` is the master switch for the **player-facing** half: when false it
forces `registration`, `deletion` and `restoration` off, so callers never
need to check the parent flag separately.

Two sections sit outside that override. `auto_purge` is retention, for the
reason above. `cache` is a performance setting whose own `enabled` means
something unrelated.

`retention_days` lives on `auto_purge` because the sweep enforces it, and is
reachable from the top level because it is read at least as often as a
deadline to show the player.

## Tests

`tests/bot/cogs/accounts/` runs the service against the real schema on
in-memory SQLite. A faked repository layer would only prove the service
calls the methods the fake declares, and the two behaviours most worth
pinning (balance rows arriving lazily, a ban surviving a purge) are
properties of the database.

Discord is faked: `FakeBot`, `FakeInteraction`, `FakeUser`. Command bodies are
invoked through `command.callback(cog, interaction)`, which bypasses checks —
the checks are exercised separately in `test_checks.py` via
`check_predicate`, and through `Command._check_can_run` in `test_commands.py`
for the cooldown behaviour a callback-only test cannot see.

The deletion path is driven the way a player drives it: `open_delete`, then
the modal's own `on_submit` over a typed value, so the confirmation that is
tested is the one that ships.

The extension's status cache is process-wide state, so an autouse fixture
restores it after every test.

## What changed from v1

The old version is at `archive/extensions/accounts/v1/`.

- `AccountStatus.BANNED`, plus `BanRepository` — `banned_players` existed in
  the schema precisely so a purge could not launder a ban, and nothing read it
- `StatusCache`, cutting a session per account check
- `service.purge` called a nonexistent `hard_delete_player`
- `AccountDeletedEmbed` was passed `config.retention_days`, not a field
- `purge` required a DELETED account, making `deletion.purge_mode` unreachable
- `errors.__all__` omitted `DeletionClosedError` and `RestorationClosedError`
- `/delete`'s cooldown blocked its own confirmation
- the `force_*` / `ban` / `unban` service API for `admin`
- sweep reporting with a failure cap
