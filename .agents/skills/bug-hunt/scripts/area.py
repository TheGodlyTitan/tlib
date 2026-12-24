"""One row of the Areas table."""

from dataclasses import dataclass, field

from constants import CROSS


@dataclass
class Area:
    """A group of modules one agent works on, and the models that do it."""

    number:   str
    name:     str
    names:    list[str]
    depth:    str
    hunter:   str
    verifier: str
    fixer:    str
    # Module to file, filled in from the names. A name can cover a package.
    files: dict[str, str] = field(default_factory=dict, kw_only=True)

    @property
    def modules(self) -> list[str]:
        """Return the modules that need a report."""
        extra = [CROSS] if CROSS in self.names else []
        return [*self.files, *extra]
