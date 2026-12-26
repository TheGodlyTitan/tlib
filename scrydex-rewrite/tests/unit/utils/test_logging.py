from __future__ import annotations
import subprocess
import logging
import sys
import io
from pathlib import Path

import pytest

from scrydex.utils.color_formatter import ColorFormatter
from scrydex.utils.logging import (
    stream_supports_color,
    setup_logging,
    is_docker,
)
import scrydex


@pytest.fixture(autouse=True)
def clean_loggers():
    """Restore the ``scrydex`` and root loggers after each test."""
    loggers = [logging.getLogger(), logging.getLogger("scrydex")]
    saved   = [(x.handlers[:], x.level, x.propagate) for x in loggers]
    yield
    for logger, (handlers, level, propagate) in zip(loggers, saved):
        logger.handlers[:] = handlers
        logger.setLevel(level)
        logger.propagate = propagate


class Terminal(io.StringIO):
    """A stream that says whether it is a terminal."""

    def __init__(self, is_a_tty: bool) -> None:
        super().__init__()
        self.is_a_tty = is_a_tty

    def isatty(self) -> bool:
        return self.is_a_tty


def test_import_configures_nothing():
    """A fresh interpreter has only a null handler after the import."""
    check = (
        "import logging, scrydex\n"
        "root, sdk = logging.getLogger(), logging.getLogger('scrydex')\n"
        "assert root.handlers == [] and root.level == logging.WARNING\n"
        "assert [type(h) for h in sdk.handlers] == [logging.NullHandler]\n"
        "assert sdk.propagate and sdk.level == logging.NOTSET\n"
    )
    source = Path(scrydex.__file__).parents[1]
    subprocess.run([sys.executable, "-c", check], cwd=source, check=True)


def test_setup_logging_attaches_a_handler():
    """Check that setup adds a stream handler and sets `logging.INFO`."""
    setup_logging()
    logger = logging.getLogger("scrydex")
    assert any(isinstance(h, logging.StreamHandler) for h in logger.handlers)
    assert logger.level == logging.INFO
    assert not logger.propagate


@pytest.mark.parametrize(
    ("level", "number"),
    (
        (logging.ERROR, logging.ERROR),
        (7, 7),
        ("info", logging.INFO),
        ("Debug", logging.DEBUG),
        ("WARNING", logging.WARNING),
    ),
)
def test_setup_logging_accepts_numbers_and_names(level, number):
    setup_logging(level)
    assert logging.getLogger("scrydex").level == number


def test_setup_logging_rejects_unknown_level():
    """An unknown name raises and leaves the logger alone."""
    logger = logging.getLogger("scrydex")
    before = logger.handlers[:]
    with pytest.raises(ValueError, match="VERBOSE"):
        setup_logging("VERBOSE")
    assert logger.handlers == before


def test_setup_logging_uses_the_given_handler():
    stream  = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("> %(message)s"))
    setup_logging(handler=handler)
    logging.getLogger("scrydex.api").info("sent")
    assert stream.getvalue() == "> sent\n"
    assert handler in logging.getLogger("scrydex").handlers


def test_setup_logging_replaces_handlers_but_keeps_null_ones():
    logger = logging.getLogger("scrydex")
    old    = logging.StreamHandler(io.StringIO())
    null   = logging.NullHandler()
    logger.addHandler(old)
    logger.addHandler(null)
    setup_logging()
    setup_logging()

    nulls = [h for h in logger.handlers if isinstance(h, logging.NullHandler)]
    rest  = [h for h in logger.handlers if not isinstance(h, logging.NullHandler)]
    assert null in nulls and len(nulls) == 2
    assert len(rest) == 1 and rest[0] is not old


def test_no_second_copy_reaches_the_root_logger():
    above = io.StringIO()
    logging.getLogger().addHandler(logging.StreamHandler(above))
    ours = io.StringIO()
    setup_logging(handler=logging.StreamHandler(ours))
    logging.getLogger("scrydex.api").warning("once")
    assert ours.getvalue() == "once\n"
    assert above.getvalue() == ""


def test_root_logger_configures_the_root_only():
    sdk    = logging.getLogger("scrydex")
    before = (sdk.handlers[:], sdk.level, sdk.propagate)
    stream = io.StringIO()
    old    = logging.StreamHandler(io.StringIO())
    logging.getLogger().addHandler(old)

    setup_logging("debug", handler=logging.StreamHandler(stream), root_logger=True)

    root = logging.getLogger()
    assert root.level == logging.DEBUG
    assert old not in root.handlers
    assert (sdk.handlers, sdk.level, sdk.propagate) == before
    logging.getLogger("someone.else").debug("heard")
    logging.getLogger("scrydex.api").debug("too")
    assert stream.getvalue() == "heard\ntoo\n"


@pytest.mark.parametrize("is_a_tty", (True, False))
def test_colour_only_on_a_terminal(is_a_tty: bool, monkeypatch):
    # The IDE rule: the same answer on every system, Docker included.
    monkeypatch.setenv("TERM_PROGRAM", "vscode")
    stream = Terminal(is_a_tty)
    monkeypatch.setattr(sys, "stderr", stream)
    setup_logging()
    logging.getLogger("scrydex").warning("careful")
    assert ("\x1b[" in stream.getvalue()) is is_a_tty
    assert "WARNING" in stream.getvalue()


@pytest.mark.parametrize(
    ("platform", "env", "is_a_tty", "coloured"),
    (
        ("win32", {}, True, False),
        ("win32", {"WT_SESSION": "1"}, True, True),
        ("win32", {"WT_SESSION": "1"}, False, False),
        ("linux", {}, True, True),
        ("linux", {}, False, False),
    ),
)
def test_colour_depends_on_the_system(
    platform: str, env: dict, is_a_tty: bool, coloured: bool, monkeypatch,
):
    for name in ("TERM_PROGRAM", "PYCHARM_HOSTED", "WT_SESSION", "ANSICON"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr("scrydex.utils.logging.is_docker", lambda: False)
    assert stream_supports_color(Terminal(is_a_tty)) is coloured


def test_a_traceback_is_coloured_for_this_handler_alone():
    try:
        raise ValueError("no")
    except ValueError:
        record = logging.LogRecord(
            "scrydex", logging.ERROR, "", 0, "failed", (), sys.exc_info(),
        )
    assert "\x1b[31mTraceback" in ColorFormatter().format(record)
    assert record.exc_text is None


@pytest.mark.parametrize("marker, cgroup, found", [
    (True,  None,               True),
    (False, None,               False),
    (False, "0::/docker/ab12",  True),
    (False, "0::/user.slice",   False),
])
def test_docker_is_known_by_its_files(
    monkeypatch: pytest.MonkeyPatch,
    marker:      bool,
    cgroup:      str | None,
    found:       bool,
):
    def read(path: str, encoding: str) -> io.StringIO:
        if cgroup is None:
            raise FileNotFoundError(path)
        return io.StringIO(cgroup)

    monkeypatch.setattr("os.path.exists", lambda path: marker)
    monkeypatch.setattr("os.path.isfile", lambda path: cgroup is not None)
    monkeypatch.setattr("scrydex.utils.logging.open", read, raising=False)
    assert is_docker() is found
