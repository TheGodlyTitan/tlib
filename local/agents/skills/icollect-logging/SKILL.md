---
name: icollect-logging
description: >
  How a log record is produced in iCollect: declaring the module
  logger, writing the call, choosing the level, wording the message,
  and where verbosity is configured. Use whenever Python is written or
  changed in this repo, since new code decides what it records, and
  when asked to add, remove, review, or quieten logging, to pick a
  level, to add a startup step, or to make a subsystem more or less
  verbose.
---

# iCollect Logging

A log record is written for a developer or an operator. A player never
reads one, and nothing a player sees is a log record.

## Scope

**Surface:** every `logging` call in `icollect/`, the module logger it
is made on, the message text inside it, `config/logging.yml`, and the
startup report.

**Owns:** whether an event is recorded, at what level, on which
logger, and how the call and its message are written.

**Does not own:**

- Anything a player sees. Embeds, responses, and command output are a
  separate surface with their own copy.
- The exception types raised when something fails, and which failures
  raise rather than return.
- The layout of the line the call sits on, and the import that brings
  `logging` in.

## Workflow

1. Decide whether the code records anything at all. Most modules that
   only compute or return do not. A module with no log calls declares
   no logger.
2. Declare or confirm the logger. See **The logger**.
3. For each event worth a record, run **Deciding** to get its level.
   Do this before writing the call; the level decides the verb.
4. Write the call. See **The call**, then `references/messages.md` for
   the message.
5. If the new code needs to be quieter or louder, set a level in
   `config/logging.yml`. Never add a flag to a domain config. See
   `references/configuration.md`.
6. If the new code is a startup step, add one `record()` call to the
   startup report beside it, not a block of `LOG.info` lines.
7. Run **Checklist** over every call you touched.

Convert leftovers only in a module you are already editing for another
reason. Never sweep a file you had no reason to open.

## The logger

One module-level logger, named `LOG`, declared after the import block
and before any other module-level constant.

```python
LOG = logging.getLogger(__name__)
```

`__name__` and nothing else. The package directory is on `sys.path`, so
this produces the bare dotted path — `bot.client`, `api.draw.service`,
`cache.builder` — and those are the names `config/logging.yml`
addresses. A hand-written name, an f-string, or a prefix breaks that
link.

No module attaches a handler, sets a level, calls `basicConfig`,
installs a `Filter`, or wraps the logger in a `LoggerAdapter`. All of
that lives in `icollect/utils/logging/` and is driven by
`config/logging.yml`.

Nothing in `icollect/` calls `print()`. Console output that is not a
log record does not exist.

## The call

`%`-style formatting, with the values as arguments. Never an f-string,
never `.format()`, never concatenation.

```python
LOG.info("Player %s drew %s from pool %r.", player_id, print_id, pool_id)
```

A suppressed record never renders its arguments, and a value that fails
to format produces a logging error rather than an exception at the call
site. Both are lost the moment the string is built eagerly.

One record per event. A multi-line record is acceptable only for a
rendered block, such as the startup report or a rate table, and only
when the block is the whole point of the record.

### Inside `except`

`LOG.exception` inside an `except` block, always, so the traceback is
captured. `LOG.error` is for a failure the code detected itself, with
no exception in hand.

```python
except ContentError:
    LOG.exception("Content sync failed — rolled back.")
```

Never `LOG.exception` outside an exception handler, and never
`LOG.error("...%s", e)` where `exception` would have given the
traceback.

### Never logged

The bot token, the database URL, and anything else read from `.env`.
The URL embeds credentials, so it is never a log argument, never part
of a connection-failure message, and never inside a repr of the config.

Discord IDs and usernames are fine. They are already public to anyone
in the guild.

## Levels

A level answers one question: who is this record for?

| Level | For | Reaches
|-------|-----|--------
| **DEBUG** | The developer diagnosing something that already went wrong. | The log file only
| **INFO** | The operator's record of what the application did. | Console and file
| **WARNING** | Someone who needs to fix the cause. | Console and file
| **ERROR** | Someone who needs to fix the cause, where a caller was also denied what it asked for. | Console and file
| **CRITICAL** | Nobody. Not used in this project. | n/a

### Deciding

In order. The first answer that applies wins.

1. Did the process just die? Raise, do not log.
2. Would an operator act on this? No → DEBUG.
3. Does it fire more than once per player action? Yes → DEBUG.
4. Is it a step toward something, rather than a thing that happened?
   Yes → DEBUG.
5. Did the caller fail to get what it asked for? Yes → `exception`
   inside `except`, `error` otherwise.
6. Does it need fixing, once, by somebody? Yes → WARNING.
7. Otherwise → INFO.

DEBUG is the default, and there is no volume limit on it. A record only
leaves DEBUG by earning its way out through the questions above.

## References

| Task                                                                 | Read
|----------------------------------------------------------------------|-----
| Choosing between two levels, or judging whether a WARNING belongs    | `references/levels.md`
| Wording a message, or picking a format specifier                     | `references/messages.md`
| Setting a level, adding a `modules` key, adding a startup step, or adding a verbosity control | `references/configuration.md`

## Checkist

- [ ] `LOG = logging.getLogger(__name__)`, declared once after the
      imports, and only in a module that logs.
- [ ] No handler, level, filter, adapter, `basicConfig`, or `print()`
      in module code.
- [ ] `%`-style formatting with the values as arguments.
- [ ] `LOG.exception` inside `except`, never outside it.
- [ ] No token, database URL, or other `.env` value in a message or an
      argument.
- [ ] The level survives **Deciding**.
- [ ] A WARNING is actionable and bounded.
- [ ] No new CRITICAL.
- [ ] The message names its subject and states an outcome.
- [ ] Any new verbosity control is a level in `config/logging.yml`, not
      a flag in a domain config.
- [ ] A new `modules` key is the bare dotted path and resolves to a
      real module.
