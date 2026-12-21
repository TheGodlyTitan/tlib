"""Holds the wire formats a body can arrive or leave in, JSON aside.

A codec turns bytes into plain Python values and back. It never sees an
SDK's models: a model adapter converts what a codec produced, and the
pipeline is what calls one after the other.

JSON has no codec here because every adapter parses it directly, which
is both faster and stricter than going through plain values first. An
SDK may still register one under ``application/json``.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, NoReturn, Protocol
from urllib.parse import parse_qsl, urlencode
from xml.etree import ElementTree
import csv
import io

from .errors import (
    ResponseDecodingError,
    RequestEncodingError,
)
from .messages import flatten_pairs

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from typing import Any


__all__ = (
    "StrictTreeBuilder",
    "DEFAULT_CODECS",
    "decode_text",
    "FORM_MEDIA",
    "find_codec",
    "local_name",
    "FormCodec",
    "CSVCodec",
    "XMLCodec",
    "Codec",
)


FORM_MEDIA = "application/x-www-form-urlencoded"
"""The media type of a form-encoded body."""


@runtime_checkable
class Codec(Protocol):
    """Converts between body bytes and plain Python values."""

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return `content` as dictionaries, lists and scalars.

        Raises
        ------
        `ResponseDecodingError`
            If `content` is not valid in this format.
        """
        ...

    def encode(self, value: Any) -> bytes:
        """Return plain values serialised in this format.

        Raises
        ------
        `RequestEncodingError`
            If this format cannot carry `value`.
        """
        ...


class FormCodec:
    """Reads and writes ``application/x-www-form-urlencoded``.

    A nested mapping becomes ``parent[key]`` and a list becomes
    ``parent[0]``, which is the convention Stripe, PHP and Rails share.
    """

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return the pairs as a mapping; a repeated key keeps its last."""
        text = decode_text(content, charset)
        return dict(parse_qsl(text, keep_blank_values=True))

    def encode(self, value: Any) -> bytes:
        """Return one mapping as form pairs, nesting written in brackets."""
        if not isinstance(value, dict):
            raise RequestEncodingError(
                f"a form body must be a mapping, got {type(value).__name__}",
            )
        pairs = [
            pair for name, item in value.items()
            for pair in flatten_pairs(name, item)
        ]
        return urlencode(pairs).encode("ascii")


class CSVCodec:
    """Reads a headed CSV document into one mapping per row."""

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return the rows, every value still text."""
        text = decode_text(content, charset)
        return list(csv.DictReader(io.StringIO(text, newline="")))

    def encode(self, value: Any) -> bytes:
        """Return a list of mappings as CSV, headed by the first one's keys."""
        rows = list(value)
        if not rows:
            return b""
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
        try:
            writer.writeheader()
            writer.writerows(rows)
        except (AttributeError, ValueError) as exc:
            raise RequestEncodingError(f"cannot write CSV: {exc}") from exc
        return buffer.getvalue().encode("utf-8")


class StrictTreeBuilder(ElementTree.TreeBuilder):
    """Refuses a document type, which is where entity attacks live."""

    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        """Raise for any ``<!DOCTYPE``, before its entities are expanded."""
        raise ResponseDecodingError(
            f"refused an XML document declaring a document type {name!r}",
        )


class XMLCodec:
    """Reads XML into nested mappings.

    Attributes and child elements become keys of one mapping, with
    namespaces dropped. An element holding only text becomes that text,
    and an element holding text beside attributes keeps it under
    ``text``. A repeated child becomes a list.

    Parameters
    ----------
    lists
        Child names that are always a list. XML cannot distinguish one
        item from a list of one, so a collection that may hold a single
        element has to be named.
    """

    def __init__(self, lists: Iterable[str] = ()) -> None:
        self.lists = frozenset(lists)

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return the root element's own value, without its tag."""
        parser = ElementTree.XMLParser(
            target   = StrictTreeBuilder(),
            encoding = charset,
        )
        try:
            root = ElementTree.fromstring(content, parser=parser)
        except (ElementTree.ParseError, LookupError, ValueError) as exc:
            raise ResponseDecodingError(
                f"response body is not valid XML: {exc}",
            ) from exc
        return self.read_element(root)

    def read_element(self, element: ElementTree.Element) -> Any:
        """Return one element as text or a mapping, children included."""
        text  = (element.text or "").strip()
        value: dict[str, Any] = {
            local_name(name): item for name, item in element.attrib.items()
        }

        for child in element:
            name = local_name(child.tag)
            item = self.read_element(child)
            if name in self.lists:
                value.setdefault(name, []).append(item)
            elif name not in value:
                value[name] = item
            elif isinstance(value[name], list):
                value[name].append(item)
            else:
                value[name] = [value[name], item]

        if not value:
            return text
        if text:
            value["text"] = text
        return value

    def encode(self, value: Any) -> NoReturn:
        """Raise; a mapping does not say which keys are attributes."""
        raise RequestEncodingError(
            "XMLCodec does not write XML; pass the body as bytes",
        )


DEFAULT_CODECS: Mapping[str, Codec] = {
    "application/xml": XMLCodec(),
    "text/xml":        XMLCodec(),
    "+xml":            XMLCodec(),
    "application/csv": CSVCodec(),
    "text/csv":        CSVCodec(),
    FORM_MEDIA:        FormCodec(),
}
"""The codec per media type. A ``+suffix`` key matches the whole family."""


def find_codec(
    codecs: Mapping[str, Codec],
    media:  str | None,
) -> Codec | None:
    """Return the codec for one media type, or `None` to use the adapter.

    An exact match wins over a structured suffix, so
    ``application/atom+xml`` may be registered apart from ``+xml``.
    """
    if media is None:
        return None
    exact = codecs.get(media)
    if exact is not None or "+" not in media:
        return exact
    suffix = media.rpartition("+")[2]
    return codecs.get(f"+{suffix}")


def decode_text(content: bytes, charset: str | None) -> str:
    """Return `content` as text, reading an absent charset as UTF-8.

    Raises
    ------
    `ResponseDecodingError`
        If the bytes are not valid in that charset, or it is unknown.
    """
    named = charset or "utf-8-sig"
    try:
        return content.decode(named)
    except (UnicodeDecodeError, LookupError) as exc:
        raise ResponseDecodingError(
            f"response body is not valid {named}",
        ) from exc


def local_name(tag: str) -> str:
    """Return an XML name with its ``{namespace}`` removed."""
    return tag.rpartition("}")[2]
