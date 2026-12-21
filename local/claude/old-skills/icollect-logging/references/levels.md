# Levels

Answers: What belongs at each level? When is a WARNING a WARNING rather
than a DEBUG record or an ERROR? Why is CRITICAL unused?

Run the deciding questions in `SKILL.md` first. This file settles the
cases where two answers look equally true.

## DEBUG

Everything that explains *how*. Startup progress, build summaries,
cache measurements, per-action internals, a fallback that resolved, a
buffer that flushed, a roll that landed.

```python
LOG.debug("Rolled series %s (weight=%.4f).", series_id, weight)
LOG.debug("Loaded extension %s.", module_path)
LOG.debug("Wrote %d buffered draw entries.", written)
```

DEBUG is the default for anything that fires more than once per player
action, and for every step of a sequence whose completion is reported
elsewhere. There is no volume limit — the file handler is where it goes,
and `config/logging.yml` is how it is turned off.

## INFO

Events, not steps. A record at INFO claims an operator would want to
see it on a healthy, running bot without having asked for it. That is a
short list:

- A completed player action: a command invoked, a draw taken, a payment
  made, a card graded.
- An account lifecycle change: created, deleted, restored, purged.
- An admin action, including moderation. A successful ban is an audit
  record, not a warning.
- The startup report, and the shutdown that follows a clean exit.

```python
LOG.info("User %s (%s) used '/%s'.", user.name, user.id, name)
LOG.info("Player %s restored their account.", player_id)
LOG.info("Admin %s (%s) banned player %s.", admin.name, admin.id, player_id)
```

If the record describes the application getting ready to do something
rather than having done it, it is DEBUG.

## WARNING

The application handled something it should not have had to, and the
cause is worth fixing. A WARNING is a claim that someone will act on
it.

```python
LOG.warning("No series found in %s.", self.config.source)
LOG.warning("[%s] Skipping — %s", error.scope.name, error)
LOG.warning("Pool %r odds deviate %.2f%% from configured rate.", pool_id, delta)
```

Two tests it must pass.

| Test           | Condition
|----------------|-----------
| **Actionable** | Somebody could change a file, a config value, or a line of code in response. A condition nobody would act on is DEBUG.
| **Bounded**    | It fires once per cause, not once per occurrence.

A missing icon reported on every embed render is noise; reported once in
the load summary it is a bug report. Where a per-occurrence fallback
needs recording at all, it records at DEBUG and the one-time summary
carries the warning.

A WARNING never describes normal operation, however unusual. A player
hitting a cooldown, a draw rolling a common, an empty wishlist: none of
those are warnings.

## ERROR

An operation failed and its caller did not get what it asked for, but
the application carries on. Prefer `LOG.exception` whenever an
exception is in hand.

```python
LOG.exception("Failed to sync commands to guild %s.", guild_id)
LOG.error("Transaction buffer dropped %d entries after %d retries.", count, tries)
```

A failure that is handled and recovered from, where the caller got its
answer anyway, is a WARNING. A failure that stops the process is not
logged at all — it raises, and the entry point reports it.

## CRITICAL

Unused, deliberately. A startup failure raises its subsystem's error —
`ConfigError`, `DatabaseError`, `CacheError`, `PoolError` — and the
entry point logs the exception and exits. There is no condition this
project reaches where a record is more useful than the exception that
caused it. Do not introduce one.
