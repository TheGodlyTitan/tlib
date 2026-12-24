"""Covers which values can be sent, and what each becomes on the wire."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal
from enum import IntFlag, Enum, Flag
from io import BytesIO, StringIO
from types import MappingProxyType
from typing import Annotated, Any
from uuid import UUID

import pytest

from endpoint import (
    RequestValidationError,
    ResponseDecodingError,
    RequestEncodingError,
    RequestOptions,
    DefinitionError,
    Resource,
    Query,
    operation,
    QueryStyle,
    RequestOptions,
    FormCodec,
    CSVCodec,
    Client,
    Response,
    Header,
    Result,
    Stream,
)
from endpoint.messages import encode_query
from endpoint.testing import Route

from library import Book, serve


class Own:
    def __str__(self) -> str:
        return "own"


class Bare: ...


class Items(Resource[dict]):
    @operation.get("/{id}")
    def get(
        self,
        id:  Any,
        ids: Any                      = None,
        tag: Annotated[Any, Header()] = None,
    ) -> dict: ...


# ── Scalars ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("value, text", [
    ("a", "a"), (1, "1"), (1.5, "1.5"), (True, "true"), (Own(), "own"),
    (Decimal("1.10"), "1.10"), (date(2026, 1, 2), "2026-01-02"),
    (time(1, 2), "01:02:00"), (UUID(int=1), str(UUID(int=1))),
])
def test_a_scalar_reads_the_same_wherever_it_is_sent(value, text):
    api = serve(Items)
    api.c.get(value, [value], value)
    sent = api.transport.last
    assert (sent.path, sent.query) == (f"/{text}", (("ids", text),))
    assert sent.headers["tag"] == text


@pytest.mark.parametrize("value", [b"x", ["a"], {"a": 1}, Bare(), {"a"}])
def test_a_value_with_no_text_form_is_refused_by_name(value):
    api = serve(Items)
    with pytest.raises(RequestValidationError, match="no text form"):
        api.c.get(value)
    with pytest.raises(RequestValidationError, match="'tag' cannot be sent"):
        api.c.get(1, None, value)


@pytest.mark.parametrize("value", [b"x", [None], [b"x"], [[1]], Bare()])
def test_a_query_value_with_no_text_form_is_refused_by_name(value):
    with pytest.raises(RequestValidationError, match="'ids' cannot be sent"):
        serve(Items).c.get(1, value)


@pytest.mark.parametrize("several", [
    (1, 2), {1: 0, 2: 0}.keys(), range(1, 3), (n for n in (1, 2)),
])
def test_any_iterable_is_sent_as_several(several):
    api = serve(Items)
    api.c.get(0, several)
    assert api.transport.last.query == (("ids", "1"), ("ids", "2"))


def test_a_set_inside_a_mapping_is_indexed():
    api = serve(Items)
    api.c.get(0, {"a": {1}})
    assert api.transport.last.query == (("ids[a][0]", "1"),)


class Access(IntFlag):
    READ  = 1
    WRITE = 2


class Plain(Flag):
    READ  = 1
    WRITE = 2


@pytest.mark.parametrize("flag, text", [
    (Access.READ | Access.WRITE, "3"), (Access(0), "0"),
    (Plain.READ | Plain.WRITE, "3"),
])
def test_a_flag_is_sent_as_one_number(flag, text):
    api = serve(Items)
    api.c.get(flag, flag, flag)
    sent = api.transport.last
    assert (sent.path, sent.query) == (f"/{text}", (("ids", text),))
    assert sent.headers["tag"] == text
    assert FormCodec().encode({"a": flag}) == f"a={text}".encode()
    parts = send({"a": flag}, "multipart/form-data").files
    assert parts == (("a", (None, text)),)


def test_a_mapping_that_holds_itself_is_refused():
    ring: dict[str, Any] = {}
    ring["self"] = ring
    with pytest.raises(RequestValidationError, match="holds itself"):
        RequestOptions(params=ring)
    with pytest.raises(RequestValidationError, match="holds itself"):
        serve(Items).request("GET", "/x", dict, params=ring)
    with pytest.raises(RequestEncodingError, match="holds itself"):
        FormCodec().encode(ring)


# ── Body Formats ─────────────────────────────────────────────────────────────

class Tabled(Client):
    CODECS = {"text/csv": CSVCodec()}


def send(body, media, **settings):
    api = serve(Items, **settings)
    api.request("POST", "/x", dict, body=body, media_type=media)
    return api.transport.last


def test_a_body_is_written_only_in_the_format_it_is_labelled_with():
    with pytest.raises(RequestEncodingError, match="no codec writes"):
        send({"a": 1}, "application/yaml")
    assert send(b"a: 1", "application/yaml").content == b"a: 1"
    assert send({"a": 1}, "application/vnd.api+json").json() == {"a": 1}


@pytest.mark.parametrize("label, content", [
    ("text/plain", b"\xc3\xa9"),
    ("text/plain; charset=utf-8", b"\xc3\xa9"),
    ("text/plain; charset=latin-1", b"\xe9"),
])
def test_text_is_written_in_the_charset_its_label_names(label, content):
    assert send("\u00e9", label).content == content


@pytest.mark.parametrize("charset", ["ascii", "no-such-charset"])
def test_text_a_charset_cannot_write_is_refused(charset):
    with pytest.raises(RequestEncodingError, match=charset):
        send("\u00e9", f"text/plain; charset={charset}")


class Latin:
    def encode(self, value):
        return "caf\u00e9".encode("latin-1")

    def decode(self, content, charset=None):
        return content


class Latinate(Client):
    CODECS = {"text/x": Latin()}


def test_a_text_codec_that_does_not_write_utf_8_is_refused():
    with pytest.raises(RequestEncodingError, match="utf-8"):
        send({"a": 1}, "text/x; charset=utf-8", base=Latinate)


def test_a_table_and_a_form_are_checked_like_text():
    rows = [{"a": "\u00e9"}]
    sent = send(rows, "text/csv; charset=latin-1", base=Tabled)
    assert "\u00e9".encode("latin-1") in sent.content
    with pytest.raises(RequestEncodingError, match="no text form"):
        FormCodec().encode({"a": b"x"})


FORM = "multipart/form-data"


@pytest.mark.parametrize("body, media, label, kept", [
    ({"scan": b"x"}, FORM, FORM,                                  False),
    ({"scan": b"x"}, FORM, "application/json",                    False),
    ({"scan": b"x"}, FORM, "multipart/mixed; boundary=a",         False),
    ({"scan": b"x"}, FORM, f"{FORM}; x-boundary=a",               False),
    ({"scan": b"x"}, FORM, f'{FORM}; boundary=""',                False),
    ({"scan": b"x"}, FORM, f"{FORM}; boundary=a",                 True),
    ({"scan": b"x"}, FORM, f'{FORM};charset=utf-8; Boundary="a"', True),
    ({},             FORM, FORM,                                  True),
    (b"--a--", "multipart/related", "multipart/related; boundary=a", True),
])
def test_an_upload_keeps_only_a_label_its_parts_can_be_read_with(
    mode, body, media, label, kept,
):
    """The transport writes one with the boundary where none is left."""
    transport = mode.mock(Route.json("POST", "/up", {}))
    library   = mode.library(transport)
    mode.run(lambda: library.request(
        "POST", "/up", dict,
        body       = body,
        media_type = media,
        headers    = {"content-type": label},
    ))
    found = transport.last.headers.get("content-type")
    assert found == (label if kept else None)


def test_an_uploads_label_in_the_options_is_replaced_too(mode):
    transport = mode.mock(Route.json("POST", "/up", {}))
    options   = RequestOptions(headers={"Content-Type": FORM})
    mode.run(lambda: mode.library(transport).request(
        "POST", "/up", dict,
        body       = {"scan": b"x"},
        media_type = FORM,
        options    = options,
    ))
    assert "Content-Type" not in transport.last.headers


def test_an_uploads_label_that_is_not_text_is_refused():
    api = serve(Items)
    with pytest.raises(RequestValidationError, match="must be text"):
        api.request(
            "POST", "/up", dict,
            body       = {"scan": b"x"},
            media_type = FORM,
            headers    = {"Content-Type": FORM.encode()},
        )


def test_multipart_values_become_fields_and_files():
    parts = send({
        "id": UUID(int=1), "none": None, "tags": ["a", 2], "scan": b"raw",
        "named": ("a.txt", b"x"), "view": memoryview(b"v"),
    }, "multipart/form-data").files
    assert parts == (
        ("id", (None, str(UUID(int=1)))), ("tags", (None, "a")),
        ("tags", (None, "2")), ("scan", b"raw"), ("named", ("a.txt", b"x")),
        ("view", b"v"),
    )
    model = send(Book(1, "One"), "multipart/form-data").files
    assert model == (("id", (None, "1")), ("title", (None, "One")))
    assert send(b"raw", "multipart/form-data").files == (("file", b"raw"),)
    file = BytesIO(b"x")
    assert send({"f": [file]}, "multipart/form-data").files == (("f", file),)


@pytest.mark.parametrize("part", [
    Bare(), {"a": 1}, [[1]], StringIO("x"), ("name",), ("name", 3),
])
def test_a_multipart_value_that_cannot_be_sent_is_refused(part):
    with pytest.raises(RequestEncodingError, match="multipart .*'part'"):
        send({"part": part}, "multipart/form-data")


class Awaited:
    async def read(self, size: int = -1) -> bytes:
        return b"x"


@pytest.mark.parametrize("part", [
    Awaited(), ("a.bin", Awaited()), [Awaited()],
])
def test_a_file_that_must_be_awaited_is_refused_before_sending(part):
    with pytest.raises(RequestEncodingError, match="'part'.*`await`"):
        send({"part": part}, "multipart/form-data")


# ── Responses ────────────────────────────────────────────────────────────────

class Files(Resource[dict]):
    @operation.get("/")
    def data(self) -> bytes | None: ...

    @operation.get("/")
    def text(self) -> str | None: ...

    @operation.get("/")
    def reply(self) -> Response | None: ...

    @operation.get("/")
    def pair(self) -> Result[bytes | None]: ...

    @operation.get("/")
    def bare(self) -> Result: ...

    @operation.get("/")
    def held(self) -> Result[Stream]: ...


def test_an_optional_framework_type_is_the_type_itself():
    api = serve(Files, b"raw", kind="image/png")
    assert (api.c.data(), api.c.text()) == (b"raw", "raw")
    assert api.c.reply().content == b"raw"
    assert api.c.pair().value == b"raw"
    empty = serve(Files, b"")
    assert (empty.c.data(), empty.c.text()) == (None, None)


def test_a_result_that_cannot_be_built_is_refused():
    api = serve(Files)
    for call in (api.c.bare, api.c.held):
        with pytest.raises(DefinitionError):
            call()
    with pytest.raises(DefinitionError):
        api.request("GET", "/", Result[Stream])
    assert api.transport.calls == []


@dataclass
class Row:
    a: str


@pytest.mark.parametrize("mark", [b"", b"\xef\xbb\xbf"])
def test_a_byte_order_mark_is_not_text(mark):
    assert Response(200, {}, mark + b"hi").text() == "hi"
    assert CSVCodec().decode(mark + b"a\n1\n", None) == [{"a": "1"}]


@pytest.mark.parametrize("content", [
    b"a\n1,2\n", b"a\n" + b"x" * 200_000 + b"\n",
])
def test_a_csv_that_cannot_be_read_is_an_endpoint_error(content):
    with pytest.raises(ResponseDecodingError, match="CSV"):
        CSVCodec().decode(content, None)


class Bound(str, Enum):
    LEAST = "gte"


def test_a_mapping_key_is_written_as_a_value_is():
    api = serve(Items)
    api.c.get(0, {Bound.LEAST: 5, True: 1})
    assert api.transport.last.query == (("ids[gte]", "5"), ("ids[true]", "1"))
    with pytest.raises(RequestValidationError, match="'ids' cannot be sent"):
        api.c.get(0, {b"x": 1})


class Older(Enum):
    MOST = "lte"


class Bounded(Resource[dict]):
    @operation.get("/b")
    def get(
        self,
        low:  Annotated[Any, Query(Bound.LEAST, send_none=True)] = None,
        high: Annotated[Any, Query(Older.MOST, send_none=True)]  = None,
    ) -> dict: ...


def test_an_empty_parameter_with_an_enum_name_is_named_by_its_value():
    api = serve(Bounded)
    api.c.get(None, None)
    assert [(str(k), v) for k, v in api.transport.last.query] == [
        ("gte", ""), ("lte", ""),
    ]


# ── Mappings and refusals ────────────────────────────────────────────────────

class TwoPlaces(Resource[dict]):
    @operation.get("/x")
    def get(
        self, at: Annotated[Any, Query(encoder=lambda v: f"{v:.2f}")],
    ) -> dict: ...


def test_an_encoder_applies_at_every_depth_of_a_mapping():
    api = serve(TwoPlaces)
    api.c.get({"gte": 1, "in": [2]})
    assert api.transport.last.query == (
        ("at[gte]", "1.00"), ("at[in][0]", "2.00"),
    )


def test_any_mapping_is_written_in_brackets():
    api = serve(Items)
    api.c.get(0, MappingProxyType({"a": MappingProxyType({"b": 1})}))
    assert api.transport.last.query == (("ids[a][b]", "1"),)


@pytest.mark.parametrize("style", QueryStyle)
def test_an_empty_collection_emits_nothing_in_any_style(style):
    assert encode_query("id", [], style) == []


@pytest.mark.parametrize("value", [bytearray(b"x"), memoryview(b"x")])
def test_a_buffer_is_refused_in_a_query(value):
    with pytest.raises(RequestValidationError, match="'ids' cannot be sent"):
        serve(Items).c.get(1, value)


def test_a_refused_form_value_is_named():
    with pytest.raises(RequestEncodingError, match=r"'a\[b\]' cannot be sent"):
        FormCodec().encode({"a": {"b": b"x"}})


class IterableWithText:
    def __iter__(self):
        return iter([1])

    def __str__(self) -> str:
        return "several"


def test_an_iterable_with_its_own_text_is_refused():
    with pytest.raises(RequestValidationError, match="no text form"):
        serve(Items).c.get(IterableWithText())
