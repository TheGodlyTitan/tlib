"""Covers the model adapters and the codecs, and the line between them."""
from __future__ import annotations
from typing import Annotated, Any, Literal, NotRequired, TypedDict
from collections import ChainMap, UserDict
from dataclasses import dataclass, field
from types import MappingProxyType
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

import pytest

import msgspec
import pydantic

from endpoint import (
    ResponseValidationError,
    ResponseDecodingError,
    RequestEncodingError,
    ConfigurationError,
    AdapterRegistry,
    PydanticAdapter,
    DefinitionError,
    MsgspecAdapter,
    StdlibAdapter,
    DictAdapter,
    FORM_MEDIA,
    operation,
    FormCodec,
    Resource,
    XMLCodec,
    CSVCodec,
    HTTPMethod,
    Client,
    mount,
    Body,
)
from endpoint.testing import MockTransport, Route


class Kind(StrEnum):
    FIRE = "fire"


@dataclass
class Ref:
    name: str
    url:  str = ""


@dataclass
class Page[T]:
    results: list[T]
    after:   str | None = field(default=None, metadata={"alias": "next"})


@dataclass
class Card:
    id:     int
    kind:   Kind
    seen:   datetime
    price:  Decimal
    refs:   dict[str, Ref]
    pair:   tuple[int, Ref]
    either: Ref | str | None              = None
    state:  Literal["open", "shut"]       = "open"


class Loose(TypedDict):
    ref:   Ref
    extra: NotRequired[list[Ref]]


class PydanticRef(pydantic.BaseModel):
    name: str
    page: int | None = pydantic.Field(default=None, alias="pageNumber")


class StructRef(msgspec.Struct, omit_defaults=True):
    name: str
    page: int | None = None


CARD = {
    "id": 1, "kind": "fire", "seen": "2026-01-02T03:04:05Z", "price": "1.10",
    "refs": {"a": {"name": "x", "ignored": 1}}, "pair": [1, {"name": "y"}],
}


# ── Standard Library Types ───────────────────────────────────────────────────

def test_a_dataclass_is_built_all_the_way_down():
    card = StdlibAdapter().convert(CARD, Card)
    assert card.kind      is Kind.FIRE
    assert card.seen.year == 2026
    assert card.price     == Decimal("1.10")
    assert card.refs      == {"a": Ref("x")}
    assert card.pair      == (1, Ref("y"))


@pytest.mark.parametrize("either, expected", [
    ({"name": "z"}, Ref("z")), ("text", "text"), (None, None),
])
def test_a_union_picks_the_member_that_fits(either, expected):
    built = StdlibAdapter().convert({**CARD, "either": either}, Card)
    assert built.either == expected


def test_a_generic_dataclass_fills_its_parameter():
    raw  = {"results": [{"name": "x"}], "next": "u"}
    page = StdlibAdapter().convert(raw, Page[Ref])
    assert page == Page([Ref("x")], "u")
    nested = StdlibAdapter().convert({"results": [raw]}, Page[Page[Ref]])
    assert nested.results[0].results == [Ref("x")]


def test_a_typed_dict_stays_a_dictionary():
    built = StdlibAdapter().convert(
        {"ref": {"name": "x"}, "extra": [{"name": "y"}], "new": 1}, Loose,
    )
    assert built == {"ref": Ref("x"), "extra": [Ref("y")], "new": 1}


@pytest.mark.parametrize("change, where", [
    ({"id": None, "refs": []},      r"\$\.refs: expected an object"),
    ({"kind": "wet"},               r"\$\.kind"),
    ({"pair": [1]},                 r"\$\.pair: expected 2"),
    ({"state": "ajar"},             r"\$\.state"),
    ({"refs": {"a": {}}},           r"\$\.refs\.a: Ref is missing name"),
    ({"either": 5},                 r"\$\.either: int fits no member"),
])
def test_a_wrong_structure_is_rejected_where_it_is(change, where):
    with pytest.raises(ResponseValidationError, match=where):
        StdlibAdapter().convert({**CARD, **change}, Card)


def test_a_wrong_scalar_is_passed_through():
    """The documented limit: neither dataclasses nor this check one."""
    assert StdlibAdapter().convert({"name": 5}, Ref).name == 5


def test_a_foreign_model_is_refused_not_faked():
    with pytest.raises(DefinitionError, match="PydanticRef"):
        StdlibAdapter().convert({"name": "x"}, PydanticRef)


def test_encoding_uses_aliases_and_omits_none():
    adapter = StdlibAdapter()
    assert adapter.encode(Page([Ref("x")], "u")) == (
        b'{"results": [{"name": "x", "url": ""}], "next": "u"}'
    )
    assert adapter.encode(Page([])) == b'{"results": []}'


# ── Every Adapter ────────────────────────────────────────────────────────────

ADAPTERS = [
    (StdlibAdapter,   Ref),
    (PydanticAdapter, PydanticRef),
    (MsgspecAdapter,  StructRef),
    (AdapterRegistry, Ref),
    (AdapterRegistry, PydanticRef),
    (AdapterRegistry, StructRef),
]


@pytest.mark.parametrize("make, model", ADAPTERS)
def test_every_adapter_keeps_the_same_contract(make, model):
    adapter = make()
    built   = adapter.decode(b'[{"name": "x"}]', list[model])
    assert built == [model(name="x")]
    assert adapter.convert({"name": "x"}, model) == model(name="x")
    assert adapter.decode(b"", model) is None

    with pytest.raises(ResponseDecodingError):
        adapter.decode(b"{nope", model)
    with pytest.raises(ResponseValidationError):
        adapter.decode(b"{}", model)
    with pytest.raises(ResponseValidationError):
        adapter.convert({}, model)
    with pytest.raises(RequestEncodingError):
        adapter.encode({"x": object()})


@pytest.mark.parametrize("make, model", [
    (PydanticAdapter, PydanticRef), (MsgspecAdapter, StructRef),
])
def test_validating_adapters_reject_a_wrong_scalar(make, model):
    with pytest.raises(ResponseValidationError):
        make().decode(b'{"name": 5}', model)


@pytest.mark.parametrize("make, model", [
    (PydanticAdapter, PydanticRef), (MsgspecAdapter, StructRef),
])
def test_a_text_format_has_its_numbers_read(make, model):
    """XML and CSV carry no numbers, only text spelling them."""
    key   = "pageNumber" if model is PydanticRef else "page"
    built = make().convert({"name": "x", key: "7"}, model)
    assert built.page == 7


def test_models_inside_a_container_are_encoded():
    built = PydanticRef(name="x", pageNumber=2)
    assert PydanticAdapter().encode([built]) == (
        b'[{"name": "x", "pageNumber": 2}]'
    )


def test_a_null_in_a_plain_mapping_is_kept():
    assert PydanticAdapter().encode({"a": None}) == b'{"a": null}'


# ── The Registry ─────────────────────────────────────────────────────────────

def test_each_type_goes_to_its_own_library():
    registry = AdapterRegistry()
    pairs    = [
        (Page[Ref],          StdlibAdapter),
        (list[PydanticRef],  PydanticAdapter),
        (StructRef | None,   MsgspecAdapter),
        (dict[str, Any],     StdlibAdapter),
    ]
    for target, expected in pairs:
        assert isinstance(registry.adapter_for(target), expected)


def test_a_value_is_encoded_by_its_own_library():
    registry = AdapterRegistry()
    assert registry.encode(StructRef("x"))     == b'{"name":"x"}'
    assert registry.encode([PydanticRef(name="x")]) == b'[{"name": "x"}]'
    assert registry.encode({"a": Ref("x")}) == b'{"a": {"name": "x", "url": ""}}'


type CardAlias = StructRef


def test_an_alias_of_a_model_goes_to_its_library():
    assert isinstance(AdapterRegistry().adapter_for(CardAlias), MsgspecAdapter)


class FrozenRef(msgspec.Struct, frozen=True):
    name: str


@pytest.mark.parametrize("value", [
    {"a": FrozenRef("x")},
    (FrozenRef("x"),),
    {FrozenRef("x")},
    frozenset({FrozenRef("x")}),
    [1, FrozenRef("x")],
])
def test_a_model_is_found_in_any_container(value):
    assert b'"name":"x"' in AdapterRegistry().encode(value)


def test_one_type_cannot_mix_two_libraries():
    with pytest.raises(DefinitionError, match="msgspec and pydantic"):
        AdapterRegistry().adapter_for(PydanticRef | StructRef)


def test_a_registered_adapter_is_asked_first():
    registry = AdapterRegistry()
    registry.register(lambda target: target is Ref, DictAdapter())
    assert registry.decode(b'{"name": "x"}', Ref) == {"name": "x"}


# ── Codecs ───────────────────────────────────────────────────────────────────

XML = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="urn:a" xmlns:b="urn:b" count="2">
  <title>One</title><b:item id="1">first</b:item><b:item id="2"/><empty/>
</feed>"""


def test_xml_becomes_nested_mappings():
    assert XMLCodec().decode(XML) == {
        "count": "2", "title": "One", "empty": "",
        "item": [{"id": "1", "text": "first"}, {"id": "2"}],
    }


def test_a_named_child_is_a_list_even_alone():
    assert XMLCodec(lists=["a"]).decode(b"<r><a>1</a></r>") == {"a": ["1"]}
    assert XMLCodec().decode(b"<r><a>1</a></r>")            == {"a": "1"}


@pytest.mark.parametrize("content, expected", [
    ("<p>Why <em>W</em></p>",              {"em": "W", "text": "Why W"}),
    ("<p><em>W</em> are great</p>",        {"em": "W", "text": "W are great"}),
    ("<p>Why <em>W</em> are great</p>",
     {"em": "W", "text": "Why W are great"}),
    ("<p>a<b x='1'>b<i>c</i></b>d</p>",
     {"b": {"x": "1", "i": "c", "text": "bc"}, "text": "abcd"}),
    ("<p>\n  <em>W</em>\n  <em>X</em>\n</p>", {"em": ["W", "X"]}),
])
def test_all_of_an_elements_text_is_kept(content, expected):
    assert XMLCodec().decode(content.encode()) == expected


@pytest.mark.parametrize("lists, content, expected", [
    ((), "<a text='attr'>body</a>",         {"text": ["attr", "body"]}),
    ((), "<a>own<text>child</text></a>",    {"text": ["child", "ownchild"]}),
    ((), "<f entry='q'><entry>1</entry></f>", {"entry": ["q", "1"]}),
    (("entry",), "<f entry='q'><entry>1</entry></f>", {"entry": ["q", "1"]}),
])
def test_a_name_used_twice_becomes_a_list(lists, content, expected):
    assert XMLCodec(lists=lists).decode(content.encode()) == expected


@pytest.mark.parametrize("content, expected", [
    (b'<a xmlns:x="urn:x" id="1" x:id="2"/>',         {"id": ["1", "2"]}),
    (b'<a xmlns:x="urn:x" id="1" x:id="2"><id>3</id></a>',
     {"id": ["1", "2", "3"]}),
    (b'<p lang="en" xml:lang="en">hi</p>',
     {"lang": "en", "text": "hi"}),
    (b'<a xmlns:x="u:x" xmlns:y="u:y" id="1" x:id="2" y:id="1"/>',
     {"id": ["1", "2"]}),
    (b'<a xmlns:x="u:x" xmlns:y="u:y" id="1" x:id="2" y:id="2"/>',
     {"id": ["1", "2"]}),
    (b'<a xmlns:x="u:x" xmlns:y="u:y" id="1" x:id="1" y:id="2"/>',
     {"id": ["1", "2"]}),
    (b'<a xmlns:x="u:x" xmlns:y="u:y" id="12" x:id="1" y:id="2"/>',
     {"id": ["12", "1", "2"]}),
])
def test_attributes_differing_only_by_namespace_lose_no_value(content, expected):
    assert XMLCodec().decode(content) == expected


def test_one_list_name_passed_as_a_string_is_refused():
    with pytest.raises(ConfigurationError, match="entry"):
        XMLCodec(lists="entry")
    assert XMLCodec(lists="a").decode(b"<r><a>1</a></r>") == {"a": ["1"]}


def test_a_document_type_is_refused():
    bomb = (
        b'<!DOCTYPE r [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;">]>'
        b"<r>&b;</r>"
    )
    system = b'<!DOCTYPE r SYSTEM "r.dtd"><r/>'
    public = b'<!DOCTYPE r PUBLIC "p" "r.dtd"><r/>'
    for content in (bomb, bomb.decode().encode("utf-16"), system, public):
        with pytest.raises(ResponseDecodingError, match="document type"):
            XMLCodec().decode(content)


def test_malformed_xml_is_a_decoding_error():
    with pytest.raises(ResponseDecodingError):
        XMLCodec().decode(b"<r>")


@pytest.mark.parametrize("charset", [
    "utf8", "utf_8", "utf-8-sig", "shift_jis", "gbk", "UTF16", "utf-16-le",
])
def test_xml_is_read_in_any_charset_python_knows(charset):
    content = "<a>\u65e5\u672c</a>".encode(charset)
    assert XMLCodec().decode(content, charset) == "\u65e5\u672c"


@pytest.mark.parametrize("charset", [
    "utf-8\x00", "utf-8\ud800", "punycode", "idna",
])
def test_a_charset_xml_cannot_be_read_in_is_a_decoding_error(charset):
    with pytest.raises(ResponseDecodingError):
        XMLCodec().decode("<a>\u65e5\u672c</a>".encode(), charset)


@pytest.mark.parametrize("charset", ["punycode", "idna"])
def test_xml_is_never_decoded_with_a_quadratic_codec(charset):
    content = "<a>\u00e9</a>".encode(charset)
    with pytest.raises(ResponseDecodingError):
        XMLCodec().decode(content, charset)


def test_a_utf_16_body_labelled_with_one_byte_charset_is_refused():
    content = "<a>\u00e9\u00e9</a>".encode("utf-16-le")
    with pytest.raises(ResponseDecodingError):
        XMLCodec().decode(content, "latin1")


def test_namespaces_are_dropped_from_xml_attributes():
    content = b'<a xmlns:x="urn:x" x:id="2"/>'
    assert XMLCodec().decode(content) == {"id": "2"}


def test_whitespace_round_an_xml_value_is_stripped():
    assert XMLCodec().decode(b"<r><a>\n  1\n</a></r>") == {"a": "1"}
    beside = XMLCodec().decode(b'<a x="1">\n  t\n</a>')
    assert beside == {"x": "1", "text": "t"}


def test_a_declared_multi_byte_charset_is_a_decoding_error():
    content = b'<?xml version="1.0" encoding="Shift_JIS"?><a/>'
    with pytest.raises(ResponseDecodingError):
        XMLCodec().decode(content)


def test_csv_rows_are_keyed_by_their_header():
    rows = CSVCodec().decode(b'\xef\xbb\xbfa,b\r\n1,"x\ny"\r\n')
    assert rows == [{"a": "1", "b": "x\ny"}]


def test_a_form_body_must_be_a_mapping():
    with pytest.raises(RequestEncodingError, match="mapping"):
        FormCodec().encode([1])


@pytest.mark.parametrize("kind", [MappingProxyType, UserDict, ChainMap])
def test_a_form_body_may_be_any_mapping(kind):
    assert FormCodec().encode(kind({"a": 1})) == b"a=1"


@pytest.mark.parametrize("body", [{"a": "\ud800"}, {"\ud800": 1}])
def test_a_form_body_that_cannot_be_written_is_refused(body):
    with pytest.raises(RequestEncodingError, match="utf-8: surrogates"):
        FormCodec().encode(body)


def test_a_form_escape_is_read_as_utf_8_or_refused():
    assert FormCodec().decode(b"a=%C3%A9", "us-ascii") == {"a": "\u00e9"}
    assert FormCodec().decode(b"a=%C3%A9", "latin-1") == {"a": "\u00e9"}
    for body, charset in ((b"a=%E9", "latin-1"), (b"%FF=1", None)):
        with pytest.raises(ResponseDecodingError, match="UTF-8"):
            FormCodec().decode(body, charset)


# ── The Response Decides ─────────────────────────────────────────────────────

class Api(Client):
    HOST    = "https://api.test"
    ADAPTER = AdapterRegistry


def answer(media, content):
    route = Route("GET", "/x", content=content, headers={"content-type": media})
    return MockTransport([route])


@pytest.mark.parametrize("media, content", [
    ("application/json",               b'{"name": "x", "page": 7}'),
    ("application/problem+json",       b'{"name": "x", "page": 7}'),
    ("application/xml; charset=utf-8", b'<r name="x" page="7"/>'),
    ("application/atom+xml",           b"<r><name>x</name><page>7</page></r>"),
])
def test_one_model_reads_from_any_format(media, content):
    api = Api(transport=answer(media, content))
    assert api.request("GET", "/x", StructRef) == StructRef("x", 7)


def test_text_honours_the_response_charset():
    api = Api(transport=answer("text/plain; charset=latin-1", b"caf\xe9"))
    assert api.request("GET", "/x", str) == "caf\u00e9"


def test_an_adapter_without_convert_is_named():
    class JsonOnly:
        def decode(self, content, target): ...
        def encode(self, value): ...

    api = Api(transport=answer("text/csv", b"a\n1\n"), adapter=JsonOnly())
    with pytest.raises(ConfigurationError, match="no convert"):
        api.request("GET", "/x", list)


# ── Accepted Decisions ───────────────────────────────────────────────────────

class VersionedNotes(Resource[dict]):
    PATH = "/notes"

    @operation(HTTPMethod.GET, "/", media_type="application/json; version=1")
    def get(self) -> dict: ...

    @operation(HTTPMethod.POST, "/")
    def send(
        self,
        body: Annotated[dict, Body(media_type=f"{FORM_MEDIA}; charset=utf-8")],
    ) -> dict: ...


class VersionedApi(Client):
    HOST = "https://api.test"

    @mount()
    def notes(self) -> VersionedNotes: ...


@pytest.mark.parametrize("label", [
    "application/json", "application/json; version=1", "Application/JSON",
])
def test_media_type_parameters_are_not_compared(label):
    transport = MockTransport([
        Route("GET", "/notes", 200, b"{}", {"content-type": label}),
    ])
    assert VersionedApi(transport=transport).notes.get() == {}
    assert transport.last.headers["Accept"] == "application/json; version=1"


def test_a_body_media_type_with_a_parameter_keeps_its_codec():
    transport = MockTransport([Route.json("POST", "/notes", {})])
    VersionedApi(transport=transport).notes.send({"a": 1})
    assert transport.last.content == b"a=1"


class Embedded(pydantic.BaseModel):
    payload: pydantic.Json


def test_only_an_unparsable_body_is_a_decoding_error():
    adapter = PydanticAdapter()
    with pytest.raises(ResponseDecodingError):
        adapter.decode(b'{"payload": ', Embedded)
    for body, target in (
        (b'{"payload": "{bad"}', Embedded),
        (b'[{"payload": "{bad"}]', list[Embedded]),
    ):
        with pytest.raises(ResponseValidationError):
            adapter.decode(body, target)


@dataclass
class DefaultNote:
    id: int


class StructNote(msgspec.Struct):
    id: int


def test_a_client_naming_no_adapter_honours_annotations():
    transport = MockTransport([
        Route.json("GET", "/n", {"id": 1}), Route.json("POST", "/n", {"id": 1}),
    ])
    api = Client("https://api.test", transport=transport)
    assert api.request("GET", "/n", DefaultNote) == DefaultNote(1)

    for model, owner in (
        (Embedded, "PydanticAdapter"), (StructNote, "MsgspecAdapter"),
        (list[StructNote] | None, "MsgspecAdapter"),
    ):
        content = [{"id": 1}] if model not in (Embedded, StructNote) else {"id": 1}
        transport.add(Route.json("GET", "/n", content))
        with pytest.raises(DefinitionError, match=f"ADAPTER = {owner}"):
            api.request("GET", "/n", model)
    with pytest.raises(RequestEncodingError, match="ADAPTER = MsgspecAdapter"):
        api.request("POST", "/n", DefaultNote, body=StructNote(1))
