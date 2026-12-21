from __future__ import annotations
from typing import TYPE_CHECKING

from utils.logging import (
    StartupReport,
    startup,
)

if TYPE_CHECKING:
    from pytest import MonkeyPatch


def _marks(block: str) -> list[str]:
    """
    Pull the status mark out of every step line in a rendered block.

    Matches on the leading mark rather than on the label, so the
    header's own ` [VERSION]:` and ` [STATUS]:` lines stay out.
    """
    return [
        line[1:5] for line in block.splitlines()
        if line.startswith((" [OK]", " [!!]"))
    ]


# ── Step Marks ────────────────────────────────────────────────────────────────

def test_a_failed_step_renders_its_mark_in_its_own_position() -> None:
    report = StartupReport()
    report.record("Database connected", True, "24 tables")
    report.record("Catalog cache loaded", False, "no such table: cards")
    report.record("Draw pools initialized", True, "2 pools")

    assert _marks(report.render()) == ["[OK]", "[!!]", "[OK]"]


def test_a_failed_step_turns_the_footer_over_to_the_failed_wording() -> None:
    report = StartupReport()
    report.record("Database connected", False, "unable to open database file")

    block = report.render()

    assert "S T A R T U P   I N C O M P L E T E" in block
    assert "I C O L L E C T   I S   R E A D Y" not in block


# ── Labels ────────────────────────────────────────────────────────────────────

def test_the_block_contains_every_recorded_label() -> None:
    labels = [
        "Database connected",
        "Content synced",
        "Catalog cache loaded",
        "Draw pools initialized",
        "API services started",
        "Extensions loaded",
        "Application icons loaded",
        "Slash commands synced",
    ]
    report = StartupReport()
    for label in labels:
        report.record(label, True, "")

    block = report.render()

    assert [label for label in labels if label not in block] == []


# ── The Wordmark ──────────────────────────────────────────────────────────────

def test_the_wordmark_is_the_only_part_a_plain_stream_drops(
    monkeypatch: MonkeyPatch,
) -> None:
    report = StartupReport()
    report.record("Database connected", True, "24 tables")

    monkeypatch.setattr(startup, "stream_supports_color", lambda _: True)
    colored = report.render().splitlines()
    monkeypatch.setattr(startup, "stream_supports_color", lambda _: False)
    plain = report.render().splitlines()

    assert len(colored) - len(plain) == 7
    assert _marks("\n".join(plain)) == ["[OK]"]
