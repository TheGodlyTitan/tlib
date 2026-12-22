# Configuration

Answers: Where is a level set? What does a `modules` key look like?
Where does a new verbosity control go? What does a boot print?

## config/logging.yml

The only place a level is set. One file, read once, applied once by
`configure_logging` at the entry point.

| Key                       | Means
|---------------------------|-------
| `level`                   | The root logger's level. The ceiling — no handler sees a record below it.
| `handlers.console.level`  | What reaches stdout.
| `handlers.file.level`     | What reaches the log file.
| `modules.<name>`          | An override for one logger and its children. `null` means inherit `level`.

A `modules` key is the bare dotted module path, exactly as `__name__`
produces it: `bot.client`, `api.draw.service`, `cache.builder`. A
third-party key is that library's root logger: `discord`, `sqlalchemy`,
`aiosqlite`, `asyncio`.

A key naming a module that does not exist is a silent no-op, so verify
the path resolves when adding one.

Level names are validated at load. A misspelled level raises
`ConfigError` and the bot does not start.

## No switches outside this file

A domain config never carries a boolean that turns an output on or off.
A `log_summary`, a `log_build_summary`, or a numeric `log_level` is the
same thing a level already says, spelled twice.

The one exception is a key that changes *which entities are processed
or reported at all* rather than how loudly. Choosing the content scopes
that emit progress is a content decision; toggling a third-party
library's own logger is that library's switch, not this project's.

When adding output, the question to answer is "what level is this?",
never "should there be a flag for this?".

## Startup output

A healthy boot prints the startup report and nothing else. Every step
of the pipeline logs its progress at DEBUG, so the file holds the full
trace and the console holds the summary.

A subsystem does not render a banner of its own. There is one report,
built by `StartupReport` in `icollect/utils/logging/startup.py`,
recorded from the entry point and the client's setup hook, and emitted
as one record on the `startup` logger.

A new startup step adds one `record()` call beside itself. It does not
add a block of `LOG.info` lines.

A step that fails records `[!!]` with its reason, then lets the
exception propagate.
