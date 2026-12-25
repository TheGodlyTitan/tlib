from __future__ import annotations
from typing import NamedTuple, Self
from pathlib import Path
import sys


__all__ = (
    "project_versions",
    "Version",
)


# Every stratum is imported by its bare name, so the loaded project
# modules share no import prefix to filter `sys.modules` on. The package
# directory is what they do share, and this file sits one level inside it.
_PACKAGE = Path(__file__).resolve().parents[1]


class Version(NamedTuple):
    """
    A three-component MAJOR.MINOR.MICRO version.

    A tuple rather than a dataclass, because `icollect.version_info` is
    read the way `sys.version_info` is: it unpacks, and it compares
    against a plain tuple.
    """

    major: int
    minor: int
    micro: int

    @classmethod
    def from_str(cls, value: str) -> Self:
        """
        Parse a MAJOR.MINOR.MICRO version string.

        Parameters
        ----------
        value : `str`
            The version string to parse.

        Returns
        -------
        `Version`
            The parsed version.

        Raises
        ------
        ValueError
            If `value` is not exactly three integers separated by dots.
        """
        major, minor, micro = map(int, value.split("."))
        return cls(major, minor, micro)

    def __str__(self) -> str:
        """Return the version as MAJOR.MINOR.MICRO."""
        return f"{self.major}.{self.minor}.{self.micro}"


def project_versions() -> dict[str, Version]:
    """
    Map every loaded project module that declares a `__version__` to
    its parsed version, keyed by dotted module name.

    Reads `sys.modules`, so it reports what is imported at the moment of
    the call rather than everything on disk. The cogs are only in it
    once the extension loader has run.

    Returns
    -------
    `dict[str, Version]`
        Each module's declared version, in module-name order. Empty
        before the package itself is imported.

    Raises
    ------
    ValueError
        If a loaded module declares a `__version__` that is not
        MAJOR.MINOR.MICRO.
    """
    versions: dict[str, Version] = {}

    # sorted() first: the dict is read, not iterated live, so an import
    # on another thread cannot resize it underneath the loop.
    for name, module in sorted(sys.modules.items()):
        declared = getattr(module, "__version__", None)
        path     = getattr(module, "__file__", None)

        if declared is None or path is None:
            continue

        if Path(path).is_relative_to(_PACKAGE):
            versions[name] = Version.from_str(declared)

    return versions
