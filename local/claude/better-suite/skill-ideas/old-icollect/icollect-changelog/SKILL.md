---
name: icollect-changelog
description: >
  How changes to iCollect are communicated in the changelog: where an entry
  goes, when it is written, what earns one and how it is worded. Use after any
  code, config, content, test, migration or documentation change, when asked to
  "log this", "add a changelog entry" or "update the changelog", and when
  reviewing or correcting existing entries. `icollect-writing` governs prose on
  every other surface and explicitly not this one, so the entry grammar here
  wins inside the changelog.
---

# iCollect Changelog

One line per change, on the day it is made, written by
`scripts/changelog_append.py`.

An entry answers one question for a reader who was not there: what changed,
and in which unit. It is not a commit message, not a release note, and not an
explanation of the design.

## Scope

This skill owns everything inside the changelog file: location, timing,
what earns an entry, format, and wording. Prose on every other
surface is out of scope.

## Where to log

**The file named by `ICOLLECT_CHANGELOG_FILE`**, which is `CHANGELOG.md` at
the repository root. The script resolves it, so nothing has to pass a path.

Nothing else in the repository is a changelog. Do not write entries anywhere
else. `archive/changelogs/v1/` holds the retired v1 format and is read-only
history — never append to it.

## When to Log

The same day the change is made, as part of that work and not as a later
sweep. Each entry is appended to the bottom of the file.

## What to log

Anything that changed a file that ships, all as ordinary one-line entries:

| Change | Example module |
|---|---|
| Python code | `icollect.database.repositories`, `icollect.bot.cogs.draw` |
| Config YAML | `config.extensions`, `config.icons` |
| Content data | `content`, `neo_genesis` |
| Tests | `tests.accounts` |
| Migrations | `icollect.database.migrations` |
| Documentation | `README.md` |
| Environment variables | `env` |
| Archive moves | `archive` |
| Component version bumps | `icollect.cache`, `icollect.database` |

**One line per change, not per commit and not per file.** Seven consecutive
`icollect.database.repositories` lines, one per repository, is correct.
Collapsing them into "Updated the repositories" is not.

No category of change is exempt, including a change to the changelog standard
itself. If you believe something should be exempt, that is an owner decision,
not a judgement call at write time.

## How to log

**The script is the only writer.** Never hand-edit the file to add an entry.
It stamps the time, adds the backticks, repairs a missing final newline and
refuses a duplicate of the last line:

```bash
python .claude/skills/icollect-changelog/scripts/changelog_append.py \
    MODULE ACTION TARGET 'DESCRIPTION'
```

| Argument | Meaning |
|---|---|
| `MODULE` | Where the change happened, as a dotted path. Bare, no backticks |
| `ACTION` | How it changed. One of the verbs below, in any case |
| `TARGET` | What changed, spelled as the code spells it. Bare, no backticks |
| `DESCRIPTION` | What changed about it. Optional, single-quoted |

| Flag | Effect |
|---|---|
| `--dry-run` | Print the entry, write nothing. Use it when unsure of the wording |
| `--date` | Timestamp override, ISO `YYYY-MM-DD[ HH:MM:SS]`. For work done earlier the same day |
| `--file` | Write elsewhere. Defaults to `$ICOLLECT_CHANGELOG_FILE`, then `CHANGELOG.md` |
| `--self-check` | Sanity-run the script against a temporary file |

Exit codes: `0` written or printed, `1` refused as a duplicate of the last
entry, `2` usage error, unknown action, unparseable date, or write failure.

**Single-quote `DESCRIPTION`.** Descriptions are full of backticked
identifiers, and a backtick inside double quotes is command substitution in
bash:

```bash
# right
... icollect.bot.cogs.draw Fixed draw_specific 'Called `_finalize_draw` with 4 args for 5 parameters'

# wrong, the shell runs `_finalize_draw`
... icollect.bot.cogs.draw Fixed draw_specific "Called `_finalize_draw` with 4 args for 5 parameters"
```

## The entry format

What the script writes, and the shape every entry in the file has:

```
[<YYYY-MM-DD HH:MM:SS>] `<Module>` - <Action> `<Target>` <Description>
```

```
[2026-10-03 14:12:08] `icollect.lib.enums.scope` - Updated `ContentScope` Added `is_expand`, previously inferred from `_ORDER`
[2026-10-03 14:40:51] `icollect.cache.store` - Created `total_size_mb` Property over the loaded catalog
[2026-10-03 15:02:19] `icollect.cache` - Updated `v3.0`
```

### Module

The import path of the unit that changed, dotted from the repository root, at
whatever depth the path actually has. `icollect` is the only top-level
package — everything else is a dotted path beneath it. The same rule, not an
exception.

Non-Python modules use the name the thing actually has: `README.md`, `env`, a
content slug like `gym_heroes`.

Two forms to avoid:

- **A bare class name as the module** (`CardBrowseView`). A class name is a
  target, never a module.
- **Slash paths** (`config/icons`). Use `config.icons`.

### Action

Past tense. Pick by what actually happened:

| Action | Use when |
|---|---|
| `Created` | A new module, class, command, suite or migration now exists |
| `Deleted` | A module or package no longer exists |
| `Updated` | An existing unit changed internally |
| `Fixed` | A defect. Name the defect, not the patch |
| `Renamed` | Same thing, new identifier |
| `Moved` | Same thing, new location |
| `Added` / `Removed` | A batch entered or left a collection: content, test suites, config entries |

The script rejects anything outside this list. A verb that feels missing is an
owner decision, not a call made at write time.

`Added` is correct for a batch (`` `content` - Added `series` Remaining series
for both Official and Pocket TCG ``), but not for one class gaining one
method — that is `Updated` on the class, with the method in the description.

### Target

The identifier the reader would grep for, spelled exactly as the code spells
it: a class, method, property, option, revision id, file or content slug.

Where the old format put the class in the prose, the target field now holds
it:

```
[2026-10-03 16:20:40] `icollect.bot.config` - Updated `CommandSyncConfig` Added the `clear_stale` option
[2026-10-03 16:31:02] `icollect.database.repositories` - Updated `Repository` Added `_count_deleted`, narrowing the deleted set
```

A **version bump has no identifier** — the version is the target, and the
description is omitted:

```
[2026-10-03 15:02:19] `icollect.database` - Updated `v3.0`
```

Which components carry a version, and when a bump is warranted, are owner
decisions.

### Description

One clause of consequence. Name any further identifier the reader would grep
for, backticked.

```
[2026-10-03 11:04:33] `icollect.database.models` - Updated `DrawHistory` Added nullable `odds` and `was_pity`
```

Too thin to be useful: `` `icollect.api.content` - Updated `Card` ``
with nothing after it. If the entry would not tell you what to look at, it is
not finished.

Do not explain the design, restate the docstring, or describe the approach.

### The why clause

A `Fixed` entry whose defect is not obvious from the target carries a short
reason. This is what makes the entry worth having:

```
[2026-10-03 09:50:14] `icollect.extensions.draw` - Fixed `recency.max_attempts` Unvalidated, `0` made the roller return `None`
[2026-10-03 10:06:02] `icollect.extensions.accounts` - Fixed `__all__` Named `register_cogs`, which broke `from extensions.accounts import *`
```

A comma or a colon attaches it. No em dash.

`Created` entries take a why clause only when the unit exists to close a gap
the name does not show: `` - Created `BanRepository` `banned_players`
previously had no repository ``.

### References

**Reference related work by identifier or path, never by link.** No URLs, no
markdown links, no issue or PR numbers, no commit hashes. A migration is named
by its revision id, an archived module by its path.

### Order

The file is a flat list of entry lines. There are no headings, no date
groupings, no version or release sections, and no grouping of any kind.

- **Oldest first; append at the bottom.** The reverse of the Keep a Changelog
  convention. The script only ever appends, so this holds as long as `--date`
  is not used to backfill a day that already has later entries.
- One entry per line, consecutive, with no blank lines between them.

## How to read

There is no script for reading. Entries are one per line, so the shell already
does it:

```bash
tail -10 CHANGELOG.md                     # the last 10 entries
grep -i 'draw' CHANGELOG.md | tail -10    # the last 10 mentioning draw
grep -c '' CHANGELOG.md                   # how many entries exist
```

## Checklist

- [ ] Entry was written by `changelog_append.py`, not by hand.
- [ ] No heading, date grouping or version section was added around it.
- [ ] `MODULE` is a dotted path, not a class name and not a slash path.
- [ ] `ACTION` matches what actually happened.
- [ ] `TARGET` is spelled as the code spells it, or is the version on a bump.
- [ ] `DESCRIPTION` was single-quoted, so its backticks survived the shell.
- [ ] One line per change; the script's output was the last line of the file.
- [ ] A reader could grep the entry and find the change.
- [ ] A non-obvious `Fixed` carries its reason; no em dash used to attach it.
- [ ] A component version bump, if one happened, has its own line.
- [ ] No link, issue number or commit hash.
