from __future__ import annotations
from xml.etree import ElementTree

from endpoint.errors import ResponseDecodingError


__all__ = (
    "StrictTreeBuilder",
)


class StrictTreeBuilder(ElementTree.TreeBuilder):
    """Refuses a document type, which is where entity attacks live."""

    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        """Raise for any ``<!DOCTYPE``.

        Expat reads on through what it was given before the error comes out,
        so declared entities are still expanded. Only Expat's own limit
        (2.4.1 and newer) bounds that.
        """
        raise ResponseDecodingError(
            f"refused an XML document declaring a document type {name!r}",
        )
