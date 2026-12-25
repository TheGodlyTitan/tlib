from __future__ import annotations
import logging

import pytest

from scrydex.utils.logging import setup_logging


@pytest.fixture(autouse=True)
def clean_loggers():
    """Restore the ``scrydex`` logger after each test."""
    scrydex = logging.getLogger("scrydex")
    saved   = (scrydex.handlers[:], scrydex.level, scrydex.propagate)
    yield
    scrydex.handlers[:], scrydex.level, scrydex.propagate = saved


def test_import_configures_nothing():
    """Check that import adds only a null handler and keeps propagation."""
    logger = logging.getLogger("scrydex")
    assert [type(h) for h in logger.handlers] == [logging.NullHandler]
    assert logger.propagate
    assert logger.level == logging.NOTSET


def test_setup_logging_attaches_a_handler():
    """Check that setup adds a stream handler and sets `logging.INFO`."""
    setup_logging()
    logger = logging.getLogger("scrydex")
    assert any(isinstance(h, logging.StreamHandler) for h in logger.handlers)
    assert logger.level == logging.INFO
    assert not logger.propagate


def test_setup_logging_accepts_level_names():
    """Check that lowercase level names resolve to numeric levels."""
    setup_logging("info")
    assert logging.getLogger("scrydex").level == logging.INFO


def test_setup_logging_rejects_unknown_level():
    """Check that an unknown level name raises `ValueError`."""
    with pytest.raises(ValueError):
        setup_logging("VERBOSE")


def test_setup_logging_twice_leaves_one_handler():
    """Check that repeated setup leaves one null and one active handler."""
    logger = logging.getLogger("scrydex")
    setup_logging()
    setup_logging()
    setup_logging()

    nulls = [h for h in logger.handlers if isinstance(h, logging.NullHandler)]
    rest  = [h for h in logger.handlers if not isinstance(h, logging.NullHandler)]
    assert len(nulls) == 1
    assert len(rest) == 1
