from __future__ import annotations
from typing import TYPE_CHECKING

from .form_codec import (
    FORM_MEDIA,
    FormCodec,
)
from .csv_codec import CSVCodec
from .xml_codec import XMLCodec

if TYPE_CHECKING:
    from collections.abc import Mapping
    from .base import Codec


__all__ = (
    "DEFAULT_CODECS",
    "find_codec",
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
    codecs: Mapping[str, Codec | None],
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
