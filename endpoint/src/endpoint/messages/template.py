"""Holds the path template, its parameters, and how a value becomes a segment.

An operation's template and a mount's path are parsed once, when they are
declared. A ``request`` path is parsed each time it is used. Rendering encodes
each value as a single path segment, so an identifier containing ``/`` stays
one segment instead of silently becoming two.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field
from collections import Counter
import re

from endpoint.errors import (
    RequestValidationError,
    DefinitionError,
)

from .origins import hide_credentials
from .query import render_named
from .segments import encode_segment

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping


__all__ = (
    "PARAM_PATTERN",
    "PathTemplate",
    "check_query",
    "ROOT_PATH",
)


PARAM_PATTERN = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
"""Matches one ``{name}`` placeholder. Names are ASCII identifiers."""


def check_query(path: str) -> None:
    """Refuse a placeholder in the query or fragment of `path`.

    A value there would be encoded as a path segment, which leaves ``&``
    and ``=`` to add parameters of their own.

    Raises
    ------
    `DefinitionError`
        If a ``{name}`` follows the first ``?`` or ``#``.
    """
    start = re.search("[?#]", path)
    if start and PARAM_PATTERN.search(path, start.start()):
        raise DefinitionError(
            f"path {hide_credentials(path)!r} has a placeholder in its query "
            f"or fragment; declare a Query argument, or pass params=",
        )


@dataclass(frozen=True, slots=True)
class PathTemplate:
    """One path with zero or more ``{name}`` placeholders in it.

    Attributes
    ----------
    template : `str`
        The path as declared, normalised to start with ``/``. A trailing
        ``/`` is kept, since some APIs require one and others refuse it.
    params : `frozenset[str]`
        Every placeholder name in `template`, each listed once. Read from
        `template` when left out.
    """

    template: str
    params:   frozenset[str] = field(default_factory=frozenset[str])

    def __post_init__(self) -> None:
        if not self.params:
            names = frozenset(PARAM_PATTERN.findall(self.template))
            object.__setattr__(self, "params", names)

    @classmethod
    def parse(cls, template: str) -> PathTemplate:
        """Return the template parsed from its declared string.

        Raises
        ------
        `DefinitionError`
            If a brace is not part of a valid ``{identifier}``, if a
            placeholder is in the query or fragment, or if the same one
            appears more than once.
        """
        normalised = cls._normalise(template)

        names = PARAM_PATTERN.findall(normalised)
        if re.search("[{}]", PARAM_PATTERN.sub("", normalised)):
            raise DefinitionError(
                f"path {hide_credentials(template)!r} contains a malformed "
                f"placeholder; each brace must belong to one {{identifier}}",
            )

        check_query(template)

        params = frozenset(names)
        if len(params) != len(names):
            counts = Counter(names)
            listed = ", ".join(sorted(n for n in counts if counts[n] > 1))
            raise DefinitionError(
                f"path {hide_credentials(template)!r} repeats the "
                f"placeholder(s) {listed}; each may appear once",
            )

        return cls(template=normalised, params=params)

    @staticmethod
    def _normalise(template: str) -> str:
        """Return `template` with a leading slash, and at most one trailing."""
        text = template if template.startswith("/") else f"/{template}"
        return text.rstrip("/") + "/" if text.endswith("/") else text

    def join(self, other: PathTemplate) -> PathTemplate:
        """Return this template with `other` appended beneath it.

        The result ends as `other` does. One that is ``/`` alone names this
        template's own path, which is returned as it is.

        Raises
        ------
        `DefinitionError`
            If both templates declare the same placeholder, which would
            make one value serve two positions with no way to tell them
            apart.
        """
        shared = self.params & other.params
        if shared:
            listed = ", ".join(sorted(shared))
            raise DefinitionError(
                f"cannot mount {other.template!r} under {self.template!r}: "
                f"both declare the placeholder(s) {listed}",
            )

        if other.template == "/":
            return self
        if self.template == "/":
            return other

        return PathTemplate(
            template = self.template.rstrip("/") + other.template,
            params   = self.params | other.params,
        )

    def render(self, values: Mapping[str, object]) -> str:
        """Return the path with every placeholder substituted and encoded.

        Parameters
        ----------
        values
            One entry per name in `params`. Extra entries are ignored, so
            a bound component may pass everything it holds.

        Raises
        ------
        `RequestValidationError`
            If a placeholder has no value, or its value is `None`, or
            `encode_segment` refuses it.
        """
        missing = sorted(
            name for name in self.params
            if values.get(name) is None
        )
        if missing:
            listed = ", ".join(missing)
            raise RequestValidationError(
                f"path {hide_credentials(self.template)!r} is missing a "
                f"value for {listed}",
            )

        def substitute(match: re.Match[str]) -> str:
            name = match.group(1)
            return render_named(name, values[name], encode_segment)

        return PARAM_PATTERN.sub(substitute, self.template)

    def __iter__(self) -> Iterator[str]:
        """Yield each placeholder name, in declaration order."""
        for match in PARAM_PATTERN.finditer(self.template):
            yield match.group(1)

    def __str__(self) -> str:
        return self.template


ROOT_PATH = PathTemplate("/")
"""The path of a client, and of a component mounted nowhere."""
