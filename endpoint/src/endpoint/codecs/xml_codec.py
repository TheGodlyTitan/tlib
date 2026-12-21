from __future__ import annotations
from typing import TYPE_CHECKING, NoReturn
from xml.etree import ElementTree

from endpoint.errors import (
    ResponseDecodingError,
    RequestEncodingError,
)

from .xml_builder import StrictTreeBuilder

if TYPE_CHECKING:
    from collections.abc import Iterable
    from typing import Any


__all__ = (
    "XMLCodec",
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


def local_name(tag: str) -> str:
    """Return an XML name with its ``{namespace}`` removed."""
    return tag.rpartition("}")[2]
