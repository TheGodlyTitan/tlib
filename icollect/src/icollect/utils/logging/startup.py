from __future__ import annotations
from dataclasses import dataclass
import logging
import sys

from lib.versioning import project_versions

from .color import stream_supports_color


__all__ = (
    "StartupReport",
)


# Not `__name__`: the block goes out on the `startup` logger, the name
# `config/logging.yml` reserves and no module owns.
LOGGER = "startup"
"""The logger the report is emitted on, reserved in config/logging.yml."""

LOG = logging.getLogger(LOGGER)

_WIDTH = 76
_RULE  = "─" * _WIDTH

_TITLE   = "P O K É M O N   C O L L E C T I O N"
_TAGLINE = "Discord Collection System"
_READY   = "I C O L L E C T   I S   R E A D Y"
_FAILED  = "S T A R T U P   I N C O M P L E T E"

_WORDMARK = (
    "\033[0;37m┌\033[0;97m──┐\033[0;90m┐\033[0;37m   \033[0;97m"
    "┌────┐\033[0;90m┐\033[0;37m   ┌\033[0;97m───┐\033[0;90m┐"
    "\033[0;37m   ┌\033[0;97m──┐\033[0;90m┐\033[0;37m     ┌\033"
    "[0;97m──┐\033[0;90m┐\033[0;37m       \033[0;97m┌────┐\033["
    "0;90m┐\033[0;37m   \033[0;97m┌────┐\033[0;90m┐\033[0;37m "
    "\033[0;97m┌───────┐\033[0;90m┐\033[0m"
    "\n"
    "\033[0;37m│\033[0;94;47m▓▓\033[0;97m│\033[0;90m│\033[0;37m"
    " \033[0;97m┌─┘\033[0;94;47m▓▓▓▓\033[0;97m│\033[0;90m│\033["
    "0;37m ┌\033[0;97m─┘\033[0;94;47m▓▓▓\033[0;97m└─┐\033[0;90m"
    "┐\033[0;37m │\033[0;94;47m▓▓\033[0;97m│\033[0;90m│\033[0;3"
    "7m     │\033[0;94;47m▓▓\033[0;97m│\033[0;90m│\033[0;37m   "
    "  \033[0;97m┌─┘\033[0;94;47m▓▓▓▓\033[0;97m│\033[0;90m│\033"
    "[0;37m \033[0;97m┌─┘\033[0;94;47m▓▓▓▓\033[0;97m│\033[0;90m"
    "│\033[0;37m │\033[0;94;47m▓▓▓▓▓▓▓\033[0;97m│\033[0;90m│"
    "\033[0m"
    "\n"
    "\033[0;37m│\033[0;94;47m░░\033[0;97m│\033[0;90m│\033[0;37m"
    " │\033[0;94;47m░░\033[0;97m┌\033[0;37m───\033[0;97m┘\033[0"
    ";37m  │\033[0;94;47m░░\033[0;97m┌\033[0;37m─┐\033[0;94;47m"
    "░░\033[0;97m│\033[0;90m│\033[0;37m │\033[0;94;47m░░\033[0;"
    "97m│\033[0;90m│\033[0;37m     │\033[0;94;47m░░\033[0;97m│"
    "\033[0;90m│\033[0;37m     │\033[0;94;47m░░\033[0;37m──┬─"
    "\033[0;97m┘\033[0;90m└\033[0;37m │\033[0;94;47m░░\033[0;97"
    "m┌\033[0;37m───\033[0;97m┘\033[0;37m  └─┐\033[0;94;47m░░"
    "\033[0;37m───\033[0;97m┘\033[0;90m└\033[0m"
    "\n"
    "\033[0;37m│\033[0;90;47m▓▓\033[0;97m│\033[0;90m│\033[0;37m"
    " │\033[0;90;47m▓▓\033[0;97m│\033[0;90m│\033[0;37m     │"
    "\033[0;90;47m▓▓\033[0;97m│\033[0;90m│\033[0;37m│\033[0;90;"
    "47m▓▓\033[0;97m│\033[0;90m│\033[0;37m │\033[0;90;47m▓▓\033"
    "[0;97m│\033[0;90m│\033[0;37m     │\033[0;90;47m▓▓\033[0;97"
    "m│\033[0;90m│\033[0;37m     │\033[0;90;47m▓▓▓▓\033[0;97m│"
    "\033[0;90m│\033[0;37m   │\033[0;90;47m▓▓\033[0;97m│\033[0;"
    "90m│\033[0;37m       │\033[0;90;47m▓▓\033[0;97m│\033[0;90m"
    "│\033[0;37m   \033[0m"
    "\n"
    "\033[0;37m│░░\033[0;97m│\033[0;90m│\033[0;37m │░░\033[0;97"
    "m└───┐\033[0;90m┐\033[0;37m │░░\033[0;97m└─\033[0;37m┘░░"
    "\033[0;97m│\033[0;90m│\033[0;37m │░░\033[0;97m└───┐\033[0;"
    "90m┐\033[0;37m │░░\033[0;97m└───┐\033[0;90m┐\033[0;37m │░░"
    "\033[0;97m└───┐\033[0;90m┐\033[0;37m │░░\033[0;97m└───┐"
    "\033[0;90m┐\033[0;37m   │░░\033[0;97m│\033[0;90m│\033[0;37"
    "m   \033[0m"
    "\n"
    "\033[0;37m│\033[0;90m▒▒\033[0;97m│\033[0;90m│\033[0;37m └─"
    "┐\033[0;90m▒▒▒▒\033[0;97m│\033[0;90m│\033[0;37m └─┐\033[0;"
    "90m▒▒▒\033[0;97m┌\033[0;37m─\033[0;97m┘\033[0;37m  └─┐\033"
    "[0;90m▒▒▒▒\033[0;97m│\033[0;90m│\033[0;37m └─┐\033[0;90m▒▒"
    "▒▒\033[0;97m│\033[0;90m│\033[0;37m └─┐\033[0;90m▒▒▒▒\033[0"
    ";97m│\033[0;90m│\033[0;37m └─┐\033[0;90m▒▒▒▒\033[0;97m│"
    "\033[0;90m│\033[0;37m   │\033[0;90m▒▒\033[0;97m│\033[0;90m"
    "│\033[0;37m   \033[0m"
    "\n"
    "\033[0;37m└──\033[0;97m┘\033[0;90m└\033[0;37m   └────\033["
    "0;97m┘\033[0;90m└\033[0;37m   └───\033[0;97m┘\033[0;90m└"
    "\033[0;37m     └────\033[0;97m┘\033[0;90m└\033[0;37m   └──"
    "──\033[0;97m┘\033[0;90m└\033[0;37m   └────\033[0;97m┘\033["
    "0;90m└\033[0;37m   └────\033[0;97m┘\033[0;90m└\033[0;37m  "
    " └──\033[0;97m┘\033[0;90m└\033[0;37m   \033[0m"
).splitlines()


@dataclass(frozen=True, slots=True)
class _Step:
    """One startup step's outcome, as the report recorded it."""

    label:  str
    ok:     bool
    detail: str


class StartupReport:
    """
    Collects one outcome per startup step and renders them as one block.

    Steps render in the order they were recorded. One recorded with
    `ok=False` renders `[!!]` in its own position, and turns the
    header's status and the footer over to the failed wording.
    """

    def __init__(self) -> None:
        self._steps: list[_Step] = []

    # ── Recording ─────────────────────────────────────────────────────────────

    def record(self, label: str, ok: bool, detail: str) -> None:
        """
        Record what one startup step produced.

        Parameters
        ----------
        label : `str`
            What the step did, as the block's left column.
        ok : `bool`
            False renders `[!!]` and marks the whole boot incomplete.
        detail : `str`
            What the step produced, as the block's right column. The
            exception's message on a step that failed.
        """
        self._steps.append(_Step(label, ok, detail))

    def emit(self) -> None:
        """Log the rendered block as one record on the `startup` logger."""
        LOG.info("%s", self.render())

    # ── Rendering ─────────────────────────────────────────────────────────────

    def render(self) -> str:
        """
        Render every recorded step as the one startup block.

        The wordmark is included only when stdout supports colour. The
        rules, the header and the status lines always are.

        Returns
        -------
        `str`
            The block, newline-joined and carrying no trailing newline.
        """
        versions = project_versions()
        app      = versions.get("icollect", "unknown")
        api      = versions.get("api", "unknown")
        ok       = all(step.ok for step in self._steps)
        status   = "READY" if ok else "DEGRADED"
        footer   = _READY if ok else _FAILED

        lines = [_RULE]
        if stream_supports_color(sys.stdout):
            lines.extend(_WORDMARK)

        lines.extend([
            _TITLE.center(_WIDTH).rstrip(),
            _TAGLINE.center(_WIDTH).rstrip(),
            _RULE,
            f" [VERSION]: {app!s:<24}[API]   {api}",
            f" [STATUS]:  {status}",
            _RULE,
            *self._status_lines(),
            _RULE,
            footer.center(_WIDTH).rstrip(),
            _RULE,
        ])

        return "\n".join(lines)

    def _status_lines(self) -> list[str]:
        """Render one `[OK]` or `[!!]` line per recorded step."""
        labels = [step.label for step in self._steps]
        width  = max(map(len, labels), default=0) + 3

        lines: list[str] = []
        for step in self._steps:
            mark = "[OK]" if step.ok else "[!!]"
            lines.append(f" {mark}  {step.label:<{width}}{step.detail}")

        return lines
