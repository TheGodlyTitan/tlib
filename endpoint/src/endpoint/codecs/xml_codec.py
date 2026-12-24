from __future__ import annotations
from typing import TYPE_CHECKING, NoReturn
from xml.etree import ElementTree
import codecs

from endpoint.errors import (
    ResponseDecodingError,
    RequestEncodingError,
    ConfigurationError,
)
from endpoint.messages import decode_text

from .xml_builder import StrictTreeBuilder

if TYPE_CHECKING:
    from collections.abc import Iterable
    from typing import Any


__all__ = (
    "XMLCodec",
)


EXPAT_CHARSETS = frozenset({
    "iso-8859-1", "us-ascii", "utf-8", "utf-16", "utf-16be", "utf-16le",
})
"""The charset names Expat reads by itself."""

QUADRATIC_CHARSETS = frozenset({"idna", "punycode"})
"""Codecs too slow to run over a body a server chose."""


class XMLCodec:
    """Reads XML into nested mappings.

    Attributes and child elements become keys of one mapping, with
    namespaces dropped. An element holding only text becomes that text.
    One holding text beside attributes or children keeps it under
    ``text``: all of it in reading order, the children's included.

    A name that occurs twice becomes a list, whether it came from an
    attribute, a child or the element's own ``text``. Attributes that share
    a name and a value, such as ``lang`` and ``xml:lang``, count once.

    Parameters
    ----------
    lists
        Child names that are always a list. XML cannot distinguish one
        item from a list of one, so a collection that may hold a single
        element has to be named.

    Raises
    ------
    `ConfigurationError`
        If `lists` is one name not wrapped in a collection.
    """

    def __init__(self, lists: Iterable[str] = ()) -> None:
        # A longer string would be read as its letters. One letter is itself.
        if isinstance(lists, str) and len(lists) > 1:
            raise ConfigurationError(
                f"lists takes several names; write ({lists!r},)",
            )
        self.lists = frozenset(lists)

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return the root element's own value, without its tag."""
        try:
            root = self._parse_root(content, charset)
            return self.read_element(root)
        except (
            ElementTree.ParseError, LookupError, ValueError, RecursionError,
        ) as exc:
            raise ResponseDecodingError(
                f"response body is not valid XML: {exc}",
            ) from exc

    def _parse_root(
        self,
        content: bytes,
        charset: str | None,
    ) -> ElementTree.Element:
        """Return the root element, decoding the text where Expat cannot.

        Expat is tried first, so what it reads is read as before. It knows
        few multi-byte charsets, and not every spelling of those.
        """
        try:
            return parse_xml(content, charset)
        except (ElementTree.ParseError, LookupError, ValueError):
            if charset is None or charset.lower() in EXPAT_CHARSETS:
                raise
            if codecs.lookup(charset).name in QUADRATIC_CHARSETS:
                raise
            text = decode_text(content, charset)
            # No XML holds a NUL, and Expat would read one as a sign of UTF-16.
            if "\0" in text:
                raise
        return parse_xml(text)

    def read_element(self, element: ElementTree.Element) -> Any:
        """Return one element as text or a mapping, children included."""
        value: dict[str, Any] = {}
        seen:  set[tuple[str, str]] = set()
        for name, item in element.attrib.items():
            key = local_name(name)
            if (key, item) in seen:
                continue
            seen.add((key, item))
            if key in value:
                self.add(value, key, item)
            else:
                value[key] = item

        for child in element:
            self.add(value, local_name(child.tag), self.read_element(child))

        if not value:
            return "".join(element.itertext()).strip()
        own = (element.text, *(child.tail for child in element))
        if any(part and not part.isspace() for part in own):
            text = "".join(element.itertext()).strip()
            self.add(value, "text", text)
        return value

    def add(self, value: dict[str, Any], name: str, item: Any) -> None:
        """Put `item` under `name`, in a list where the name repeats."""
        if name not in value:
            value[name] = [item] if name in self.lists else item
        elif isinstance(value[name], list):
            value[name].append(item)
        else:
            value[name] = [value[name], item]

    def encode(self, value: Any) -> NoReturn:
        """Raise; a mapping does not say which keys are attributes."""
        raise RequestEncodingError(
            "XMLCodec does not write XML; pass the body as bytes",
        )


def parse_xml(
    document: bytes | str,
    charset:  str | None = None,
) -> ElementTree.Element:
    """Return the root element, refusing a document type."""
    parser = ElementTree.XMLParser(
        target   = StrictTreeBuilder(),
        encoding = charset,
    )
    return ElementTree.fromstring(document, parser=parser)


def local_name(tag: str) -> str:
    """Return an XML name with its ``{namespace}`` removed."""
    return tag.rpartition("}")[2]
