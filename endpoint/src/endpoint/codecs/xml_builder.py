from __future__ import annotations
from xml.etree import ElementTree

from endpoint.errors import ResponseDecodingError


__all__ = (
    "StrictTreeBuilder",
)


class StrictTreeBuilder(ElementTree.TreeBuilder):
    """Refuses a document type, which is where entity attacks live."""

    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        """Raise for any ``<!DOCTYPE``, before its entities are expanded."""
        raise ResponseDecodingError(
            f"refused an XML document declaring a document type {name!r}",
        )
