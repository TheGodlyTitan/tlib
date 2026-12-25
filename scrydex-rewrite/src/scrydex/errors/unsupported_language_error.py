from __future__ import annotations
from typing import TYPE_CHECKING

from .library_error import LibraryError

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "UnsupportedLanguageError",
)


class UnsupportedLanguageError(LibraryError):
    """A language unavailable as a path segment for the requested game.

    Attributes
    ----------
    language : `str`
        String representation of the requested language.
    tcg : `str`
        Game's API path segment.
    supported : `tuple[str, ...]`
        Available language segments, empty for unsegmented paths.
    """

    def __init__(
        self,
        tcg:       str,
        language:  Any,
        supported: tuple[str, ...],
    ) -> None:
        self.language  = str(language)
        self.tcg       = tcg
        self.supported = supported

        served = (
            "serves " + " and ".join(supported) if supported
            else "serves no language segment at all"
        )
        super().__init__(
            f"{tcg} does not serve {self.language}; it {served}",
        )
