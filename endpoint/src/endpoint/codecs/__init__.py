"""Holds the wire formats a body can arrive or leave in, JSON aside.

A codec turns bytes into plain Python values and back. It never sees an
SDK's models: a model adapter converts what a codec produced, and the
pipeline is what calls one after the other.

JSON has no codec here because every adapter parses it directly, which
is both faster and stricter than going through plain values first. An
SDK may still register one under ``application/json``.
"""
from .base import Codec
from .form_codec import (
    FORM_MEDIA,
    FormCodec,
)
from .csv_codec import CSVCodec
from .xml_codec import XMLCodec
from .registry import (
    DEFAULT_CODECS,
    find_codec,
)


__all__ = (
    "DEFAULT_CODECS",
    "FORM_MEDIA",
    "find_codec",
    "FormCodec",
    "CSVCodec",
    "XMLCodec",
    "Codec",
)
