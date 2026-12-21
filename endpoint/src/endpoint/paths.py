"""Holds the path template, its parameters, and how a value becomes a segment.

A template is parsed once when a component or operation is declared, and
rendered on every call. Rendering encodes each value as a single path
segment, so an identifier containing ``/`` stays one segment instead of
silently becoming two.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import quote
from dataclasses import dataclass, field
import re

from .errors import DefinitionError, RequestValidationError

if TYPE_CHECKING:
    from collections.abc import Mapping, Iterator


__all__ = (
    "encode_segment",
    "SEGMENT_SAFE",
    "PARAM_PATTERN",
    "PathTemplate",
    "BRACED_RUN",
)


PARAM_PATTERN = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
"""Matches one ``{name}`` placeholder. Names follow Python identifiers."""

BRACED_RUN = re.compile(r"\{[^{}]*\}")
"""Matches any braced run, so a malformed placeholder can be reported."""


SEGMENT_SAFE = ":@!$&'()*+,;="
"""Characters left literal inside a path segment.

RFC 3986 allows each of these in a ``pchar``, so encoding them would
corrupt an identifier that legitimately contains one. A namespaced id
such as ``minecraft:apple`` is the common case, and percent-encoding its
colon produces a path the API does not recognise.

``/``, ``?``, ``#``, ``%`` and space are absent, so each is encoded.
``/`` is the one that matters: an id containing a slash must stay one
segment rather than widening the path it is substituted into.
"""


def encode_segment(value: object) -> str:
    """Return `value` percent-encoded as exactly one path segment.

    Reserved characters outside `SEGMENT_SAFE` are encoded, ``/``
    included. Booleans render lowercase to match the usual API
    convention rather than Python's `str` of them.
    """
    if value is True:
        return "true"
    if value is False:
        return "false"
    return quote(str(value), safe=SEGMENT_SAFE)


@dataclass(frozen=True, slots=True)
class PathTemplate:
    """One path with zero or more ``{name}`` placeholders in it.

    Attributes
    ----------
    template : `str`
        The path as declared, normalised to start with ``/`` and to drop
        any trailing ``/`` other than the root's own.
    params : `frozenset[str]`
        Every placeholder name in `template`, each listed once.
    """

    template: str
    params:   frozenset[str] = field(default_factory=frozenset[str])

    @classmethod
    def parse(cls, template: str) -> PathTemplate:
        """Return the template parsed from its declared string.

        Raises
        ------
        `DefinitionError`
            If a braced run is not a valid ``{identifier}``, or if the
            same placeholder appears more than once.
        """
        normalised = cls._normalise(template)

        names: list[str] = []
        for match in BRACED_RUN.finditer(normalised):
            braced = match.group(0)
            if not PARAM_PATTERN.fullmatch(braced):
                raise DefinitionError(
                    f"path {template!r} contains a malformed placeholder "
                    f"{braced!r}; expected a single {{identifier}}",
                )
            names.append(braced[1:-1])

        duplicates = {name for name in names if names.count(name) > 1}
        if duplicates:
            listed = ", ".join(sorted(duplicates))
            raise DefinitionError(
                f"path {template!r} repeats the placeholder(s) {listed}; "
                f"each may appear once",
            )

        return cls(template=normalised, params=frozenset(names))

    @staticmethod
    def _normalise(template: str) -> str:
        """Return `template` with a leading slash and no trailing slash."""
        text = template if template.startswith("/") else f"/{template}"
        if len(text) > 1:
            text = text.rstrip("/")
        return text or "/"

    def join(self, other: PathTemplate) -> PathTemplate:
        """Return this template with `other` appended beneath it.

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
            template = f"{self.template}{other.template}",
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
            If a placeholder has no value, or its value is `None`.
        """
        missing = sorted(
            name for name in self.params
            if values.get(name) is None
        )
        if missing:
            listed = ", ".join(missing)
            raise RequestValidationError(
                f"path {self.template!r} is missing a value for {listed}",
            )

        def substitute(match: re.Match[str]) -> str:
            return encode_segment(values[match.group(1)])

        return PARAM_PATTERN.sub(substitute, self.template)

    def __iter__(self) -> Iterator[str]:
        """Yield each placeholder name, in declaration order."""
        for match in PARAM_PATTERN.finditer(self.template):
            yield match.group(1)

    def __str__(self) -> str:
        return self.template
