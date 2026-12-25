from __future__ import annotations
from typing import TYPE_CHECKING
from enum import StrEnum

if TYPE_CHECKING:
    from typing import Iterable


__all__ = (
    "ContentScope",
)


class ContentScope(StrEnum):
    """
    The five levels of the content tree, declared parent-first.

    A scope names a level of the hierarchy, and serves two callers: it
    identifies *what kind* of thing a content-sync log line, failure or
    policy decision is about, and it names the granularity at which two
    cards count as "the same" (draw recency exclusion). Declaration
    order is the cascade order — `SERIES` is the root and `PRINT` the
    leaf — so members compare and sort by depth.

    Values are the lowercase member names, matching the strings used in
    `config/content.yml` and `config/api/draw.yml`.
    """

    SERIES    = "series"
    EXPANSION = "expansion"
    SET       = "set"
    CARD      = "card"
    PRINT     = "print"

    # ── Ordering ──────────────────────────────────────────────────────────────

    @property
    def depth(self) -> int:
        """
        This scope's distance from the root of the content tree.

        Returns
        -------
        `int`
            0 for `SERIES`, rising to 4 for `PRINT`.
        """
        return _ORDER[self]

    # Comparison is overridden rather than inherited. `StrEnum` compares as
    # `str`, so the default `SERIES < CARD` is False — alphabetical order,
    # silently, with no indication it isn't tree order. These sort by depth,
    # which is the only ordering that means anything for a scope.

    def __lt__(self, other: object) -> bool:
        if isinstance(other, ContentScope):
            return self.depth < other.depth
        return NotImplemented

    def __le__(self, other: object) -> bool:
        if isinstance(other, ContentScope):
            return self.depth <= other.depth
        return NotImplemented

    def __gt__(self, other: object) -> bool:
        if isinstance(other, ContentScope):
            return self.depth > other.depth
        return NotImplemented

    def __ge__(self, other: object) -> bool:
        if isinstance(other, ContentScope):
            return self.depth >= other.depth
        return NotImplemented

    # ── Display ───────────────────────────────────────────────────────────────

    @property
    def label(self) -> str:
        """
        Human-readable singular label — e.g. `EXPANSION` -> "Expansion".

        Returns
        -------
        `str`
            The capitalised scope name.
        """
        return self.value.capitalize()

    @property
    def plural(self) -> str:
        """
        Human-readable plural label — e.g. `CARD` -> "Cards".

        Returns
        -------
        `str`
            The capitalised, pluralised scope name.
        """
        return "Series" if self is ContentScope.SERIES else f"{self.label}s"

    # ── Construction ──────────────────────────────────────────────────────────

    @classmethod
    def all(cls) -> list[ContentScope]:
        """
        Every member, in cascade order.

        Returns
        -------
        `list[ContentScope]`
            All scopes, from `SERIES` to `PRINT`.
        """
        return list(cls)

    @classmethod
    def parse(cls, value: str | ContentScope) -> ContentScope:
        """
        Coerce a raw value into a scope, case-insensitively.

        Parameters
        ----------
        value : `str` | `ContentScope`
            An existing member, or its name in any casing.

        Returns
        -------
        `ContentScope`
            The matching member.

        Raises
        ------
        `ValueError`
            If `value` doesn't name a scope.
        """
        if isinstance(value, cls):
            return value
        if not isinstance(value, str):
            raise ValueError(
                f"scope must be a string, got {type(value).__name__}: {value!r}"
            )
        try:
            return cls(value.strip().lower())
        except ValueError:
            raise ValueError(
                f"{value!r} is not a valid content scope — "
                f"valid scopes: {', '.join(s.value for s in cls)}"
            ) from None

    @classmethod
    def expand(cls, scopes: Iterable[str | ContentScope]) -> frozenset[ContentScope]:
        """
        Parse an iterable of raw scope values into a set of members.

        Parameters
        ----------
        scopes : `Iterable[str | ContentScope]`
            Raw scope values, as read from config.

        Returns
        -------
        `frozenset[ContentScope]`
            The parsed members, de-duplicated.

        Raises
        ------
        `ValueError`
            If any entry doesn't name a scope.
        """
        return frozenset(cls.parse(s) for s in scopes)


_ORDER: dict[ContentScope, int] = {
    scope: index for index, scope in enumerate(ContentScope)
}
