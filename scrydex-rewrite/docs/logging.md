# Logging

The SDK logs under the `scrydex` logger. Importing it configures nothing.

```python
import logging

from scrydex import setup_logging

setup_logging(logging.DEBUG)
```

- The level is a number or a level name in any case.
- `handler=` uses your handler. Otherwise records go to the error stream.
- `root_logger=True` configures the root logger, for every library.
- It replaces the logger's handlers, except `NullHandler`.
- Without `root_logger`, records do not also reach the root logger.

The default handler uses colour on a terminal. On Windows that means Windows
Terminal, ANSICON, VS Code or PyCharm. In Docker on Linux or macOS it uses
colour even without a terminal.

`client.run()` calls `setup_logging` for you, with `log_level`, `log_handler`
and `root_logger`. You can also skip `setup_logging` and configure the
`scrydex` logger with `logging` itself.
