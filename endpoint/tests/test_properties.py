"""Covers rules that hold for every input, over generated ones."""
from __future__ import annotations
from urllib.parse import parse_qsl, unquote
from datetime import date, datetime
from dataclasses import dataclass
from string import ascii_letters
from typing import Any, Literal
from fractions import Fraction
from decimal import Decimal
from random import Random
from enum import Enum
from uuid import UUID
import json
import re

import httpx2
from hypothesis import example, given, settings, strategies as st
import pytest

from endpoint import (
    ResponseValidationError,
    RequestValidationError,
    RequestEncodingError,
    AdapterRegistry,
    PydanticAdapter,
    MsgspecAdapter,
    RequestOptions,
    EndpointError,
    StdlibAdapter,
    PathTemplate,
    DictAdapter,
    QueryStyle,
    RetryPolicy,
    FormCodec,
    Response,
    XMLCodec,
    Request,
    CSVCodec,
    Client,
)
from endpoint.messages import hide_credentials, merge_headers, same_origin
from endpoint.messages.query import encode_query
from endpoint.testing import MockTransport
from endpoint.transports.httpx_messages import complete_url


# A busy machine can pause one example past Hypothesis's limit of 200 ms.
settings.register_profile("steady", deadline=None)
settings.load_profile("steady")

TEXT = st.text(st.characters(exclude_categories=["Cs"]))
NAME = st.text(ascii_letters, min_size=1, max_size=8)
HOST = "https://library.test"


# ── Paths ────────────────────────────────────────────────────────────────────

@given(TEXT)
@example("..")
@example("a/../b")
@example("a/b?c#d%2F")
@example("..\\a")
@example("..;")
@example(".. ")
def test_any_text_is_one_segment_that_reads_back_or_is_refused(value):
    """Checked on the URL HTTPX would send, which it normalises itself."""
    template = PathTemplate.parse("/books/{id}/text")
    # What some server may take a part for, once it has cut it short.
    read = {re.split("[;?#]", part)[0].rstrip() for part in re.split(r"[/\\]", value)}
    if "" in value.split("/") or read & {".", ".."}:
        with pytest.raises(RequestValidationError):
            template.render({"id": value})
        return
    sent = httpx2.URL(HOST + template.render({"id": value})).raw_path.decode("ascii")
    _, books, segment, text = sent.split("/")
    assert (books, unquote(segment), text) == ("books", value, "text")


# ── Queries ──────────────────────────────────────────────────────────────────

@given(st.lists(st.tuples(TEXT, TEXT), min_size=1))
def test_every_query_pair_arrives_as_it_was(pairs):
    url  = complete_url(Request("GET", f"{HOST}/books", tuple(pairs)))
    sent = httpx2.URL(url).query.decode("ascii")
    assert parse_qsl(sent, keep_blank_values=True) == pairs


@given(st.lists(TEXT, min_size=1), st.sampled_from([
    QueryStyle.REPEAT, QueryStyle.BRACKET, QueryStyle.INDEXED,
]))
def test_a_style_that_repeats_keeps_every_item_in_order(items, style):
    pairs = encode_query("tag", items, style)
    assert [value for _, value in pairs] == items
    names = {
        QueryStyle.REPEAT:  ["tag"] * len(items),
        QueryStyle.BRACKET: ["tag[]"] * len(items),
        QueryStyle.INDEXED: [f"tag[{at}]" for at in range(len(items))],
    }
    assert [name for name, _ in pairs] == names[style]


@given(st.dictionaries(NAME, st.recursive(
    TEXT, lambda inner: st.dictionaries(NAME, inner, min_size=1), max_leaves=6,
)))
def test_a_form_reads_back_to_its_bracketed_names(value):
    def flat(prefix, item):
        if not isinstance(item, dict):
            return {prefix: item}
        return {
            name: leaf for key, inner in item.items()
            for name, leaf in flat(f"{prefix}[{key}]", inner).items()
        }

    expected = {
        name: leaf for key, item in value.items()
        for name, leaf in flat(key, item).items()
    }
    assert FormCodec().decode(FormCodec().encode(value)) == expected


@given(st.lists(
    st.fixed_dictionaries({"a": TEXT, "b": TEXT}), min_size=1,
))
def test_csv_rows_read_back_as_they_were_written(rows):
    assert CSVCodec().decode(CSVCodec().encode(rows)) == rows


# ── Origins ──────────────────────────────────────────────────────────────────

AWKWARD = st.lists(st.sampled_from([
    "https:", "http:", "HTTPS:", "/", "//", "\\", "@", ":", "443", ":443", "?",
    "#", "library.test", "LIBRARY.test", "evil.test", ".", "%2e", "%40", "%2f",
    "\t", "\n", " ", "[", "]", "::1", "user", "。",
]), max_size=9).map("".join)


@given(AWKWARD | AWKWARD.map("https://".__add__) | TEXT)
@example("https://evil.test\\@library.test")
@example("https://library.test\\@evil.test")
@example("https://library.test:443@evil.test")
def test_a_url_judged_our_own_is_sent_to_our_own_host(url):
    """Endpoint's reading of a URL must never be kinder than HTTPX's."""
    try:
        own  = same_origin(url, HOST)
        sent = httpx2.URL(url)
    except (RequestValidationError, httpx2.InvalidURL):
        return
    if own:
        assert (sent.scheme, sent.host) == ("https", "library.test")
        assert sent.port in (None, 443)


@given(
    st.sampled_from(["https://", "http://", "//"]),
    st.text(ascii_letters + "%.-", min_size=1),
    st.text(ascii_letters + "%.-:@", min_size=1),
    st.sampled_from(["", "/path", "?q=1", "#part"]),
)
def test_a_password_is_never_shown(scheme, user, password, rest):
    marked = f"SECRET{password}"
    shown  = hide_credentials(f"{scheme}{user}:{marked}@library.test{rest}")
    assert "SECRET" not in shown
    assert "library.test" in shown


PIECES = (
    "https://", "http:/", "//", "/", ":", "@", "?", "#", "&", "=", " ", "\n",
    "a", ".test", "443",
)


def test_hiding_credentials_never_shows_more_than_the_plain_rule():
    """The floor: cut at ``?``, then drop what ends in ``@``."""
    seeded = Random(1)
    for _ in range(100_000):
        parts = seeded.choices(PIECES, k=seeded.randint(1, 9))
        parts.insert(seeded.randrange(len(parts) + 1), "SECRET")
        url   = seeded.choice(["", "https://"]) + "".join(parts)
        plain = re.sub(r"^([^/?#]*//)?[^/?#]*@", r"\1", url.partition("?")[0])
        assert "SECRET" in plain or "SECRET" not in hide_credentials(url), url


# ── Headers, Links And Waits ─────────────────────────────────────────────────

@given(st.dictionaries(NAME, TEXT), st.dictionaries(NAME, TEXT))
def test_merged_headers_name_each_header_once(base, extra):
    merged = merge_headers(base, extra)
    names  = [name.lower() for name in merged]
    assert len(set(names)) == len(names)
    assert set(names) == {name.lower() for name in (*base, *extra)}
    last = {name.lower(): value for name, value in (*base.items(), *extra.items())}
    assert {name.lower(): value for name, value in merged.items()} == last


@given(TEXT)
@example("<http://[bad>; rel=next")
def test_no_header_text_breaks_reading_a_response(text):
    response = Response(429, {
        "Link": text, "Retry-After": text, "Content-Type": text, "Date": text,
    }, request=Request("GET", HOST))
    wait = response.retry_after
    assert wait is None or wait >= 0
    assert all(isinstance(url, str) for url in response.links.values())
    assert response.charset is None or response.charset


@given(
    st.integers(1, 10 ** 6), st.floats(0, 1e6), st.floats(0, 1e6),
)
def test_a_wait_is_never_negative_or_past_the_limit(attempt, base, limit):
    policy = RetryPolicy(10 ** 7, base_delay=base, max_delay=limit)
    wait   = policy.next_delay(attempt, None)
    assert wait == pytest.approx(wait) and 0 <= wait <= limit


# ── Errors ───────────────────────────────────────────────────────────────────

class Tint(Enum):
    RED = "red"


class Rank(Enum):
    FIRST = 1


@dataclass
class Card:
    id:   int
    on:   date | None = None
    tint: Tint | None = None
    more: dict[str, Card] | None = None


class Unready:
    """A number that cannot be read yet, as a lazy one may be."""

    def __float__(self) -> float:
        raise TypeError("not ready")


ADAPTERS = [
    AdapterRegistry(), PydanticAdapter(), MsgspecAdapter(), StdlibAdapter(),
    DictAdapter(),
]
CODECS   = [CSVCodec(), FormCodec(), XMLCodec()]
KINDS    = st.sampled_from([
    Any, bool, int, float, str, bytes, date, datetime, Decimal, UUID, Tint,
    Card, list[Card], Card | None, int | str, tuple[int, ...], set[int],
    frozenset[str], dict[str, int], dict[date, int], Literal["a", 1],
])
KEYS     = st.sampled_from(["id", "on", "tint", "more"]) | TEXT
PLAIN    = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats() | TEXT,
    lambda inner: st.lists(inner) | st.dictionaries(KEYS, inner),
    max_leaves=8,
)
# Leaves out the values of `test_a_value_that_still_escapes`.
EDGES    = st.sampled_from([
    float("nan"), float("inf"), 10 ** 400, Decimal("Infinity"), 1j, {1}, int,
    Tint.RED, Card(1), object(), Unready(), [{}], {None: 1}, {(1,): 1},
])
ODD      = EDGES | st.recursive(
    PLAIN | st.binary() | st.decimals(allow_nan=False) | st.dates(),
    lambda inner: st.lists(inner) | st.tuples(inner) | st.dictionaries(
        TEXT | st.integers() | st.none() | st.binary(), inner,
    ),
    max_leaves=8,
)
BODY     = st.binary() | PLAIN.map(json.dumps).map(str.encode) | st.sampled_from([
    b"[" * 100_000, b"9" * 5000, b'"\\ud800"', b"\xef\xbb\xbf{}", b"1e999",
    b"<a>" * 5000, b"a" + b"[a]" * 5000 + b"=1", b"a=%ff",
])


def refuse(call, *args):
    """Call it, where the only error allowed is one of Endpoint's own."""
    try:
        call(*args)
    except EndpointError:
        pass


@settings(max_examples=300)
@pytest.mark.parametrize("adapter", ADAPTERS, ids=lambda a: type(a).__name__)
@given(value=ODD, body=BODY, kind=KINDS)
def test_an_adapter_raises_only_our_own_errors(adapter, value, body, kind):
    refuse(adapter.encode, value)
    refuse(adapter.convert, value, kind)
    refuse(adapter.decode, body, kind)


@settings(max_examples=300)
@pytest.mark.parametrize("codec", CODECS, ids=lambda c: type(c).__name__)
@given(value=ODD, body=BODY)
def test_a_codec_raises_only_our_own_errors(codec, value, body):
    refuse(codec.encode, value)
    refuse(codec.encode, [value])
    refuse(codec.decode, body)


@given(ODD)
def test_options_raise_only_our_own_errors(value):
    refuse(lambda: RequestOptions(params={"a": value}))
    refuse(lambda: RequestOptions(headers={"a": value}))
    refuse(lambda: RequestOptions(timeout=value))
    refuse(lambda: RequestOptions(deadline=value))


@pytest.mark.parametrize("call", [
    lambda: PydanticAdapter().convert(Decimal("sNaN"), Rank),
    lambda: MsgspecAdapter().convert(Decimal("sNaN"), float),
    lambda: MsgspecAdapter().convert(10 ** 5000, Rank),
    lambda: MsgspecAdapter().convert("\ud800", int),
])
def test_a_value_a_library_fails_on_is_a_validation_error(call):
    with pytest.raises(ResponseValidationError):
        call()


@pytest.mark.xfail(strict=True, raises=(ValueError, ArithmeticError))
@pytest.mark.parametrize("call", [
    lambda: StdlibAdapter().convert(10 ** 5000, date),
    lambda: StdlibAdapter().convert(Decimal("sNaN"), Literal["a", 1]),
])
def test_a_value_that_still_escapes(call):
    """Known faults. Once one is fixed, delete it and let ``ODD`` make it."""
    refuse(call)


@pytest.mark.parametrize(
    "number", [10 ** 5000, Fraction(10 ** 5000, 3)], ids=["int", "fraction"],
)
def test_a_number_too_long_to_write_is_refused(number):
    with pytest.raises(RequestEncodingError, match="no text form"):
        FormCodec().encode({"a": number})
    with pytest.raises(RequestValidationError, match="no text form"):
        PathTemplate.parse("/{a}").render({"a": number})
    client = Client(HOST, transport=MockTransport())
    with pytest.raises(RequestEncodingError, match="'a'.*4300 digits"):
        client.request(
            "POST", "/x", None, body={"a": number},
            media_type="multipart/form-data",
        )
