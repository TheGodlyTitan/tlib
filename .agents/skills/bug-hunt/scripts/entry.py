"""One row of the tracker."""

from dataclasses import dataclass, field
from pathlib import PurePosixPath

from constants import CLOSED, SEVERITIES
from document import is_none, words_in


@dataclass
class Entry:
    """One finding's row, its question, and the files its report lists."""

    ident:    str
    report:   str
    title:    str
    severity: str
    status:   str
    depends:  str = "none"
    after:    str = "none"
    commit:   str = "none"
    note:     str = "none"
    question: str = "none"
    answer:   str = "none"
    files:    list[str] = field(default_factory=list, kw_only=True)

    @property
    def module(self) -> str:
        """Return the module whose report holds the finding."""
        return PurePosixPath(self.report).stem

    @property
    def needs(self) -> list[str]:
        """Return the IDs that must be fixed for this fix to work."""
        return words_in(self.depends)

    @property
    def follows(self) -> list[str]:
        """Return the IDs whose fix goes first, needed or not."""
        return [*self.needs, *words_in(self.after)]

    @property
    def is_waiting(self) -> bool:
        """Return whether the fix needs an answer the owner has not given."""
        asked = not is_none(self.question)
        return self.status == "open" and asked and is_none(self.answer)

    @property
    def rank(self) -> tuple[bool, int, str]:
        """Return the sort key: closed last, worst first, then ID."""
        known = self.severity in SEVERITIES
        place = SEVERITIES.index(self.severity) if known else len(SEVERITIES)
        return self.status in CLOSED, place, self.ident
