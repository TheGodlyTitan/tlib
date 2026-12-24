"""Covers rules that hold for every input, over generated ones."""
from __future__ import annotations
from string import ascii_letters
from random import Random
from urllib.parse import parse_qsl, unquote
import re

import httpx2
from hypothesis import example, given, strategies as st
import pytest

from endpoint import (
    RequestValidationError,
    PathTemplate,
    QueryStyle,
    RetryPolicy,
    FormCodec,
    Response,
    Request,
    CSVCodec,
)
from endpoint.messages import hide_credentials, merge_headers, same_origin
from endpoint.messages.query import encode_query
from endpoint.transports.httpx_messages import complete_url


TEXT = st.text(st.characters(exclude_categories=["Cs"]))
NAME = st.text(ascii_letters, min_size=1, max_size=8)
HOST = "https://library.test"


# ── Paths ────────────────────────────────────────────────────────────────────

@given(TEXT)
@example("..")
@example("a/../b")
@example("a/b?c#d%2F")
def test_any_text_is_one_segment_that_reads_back_or_is_refused(value):
    """Checked on the URL HTTPX would send, which it normalises itself."""
    template = PathTemplate.parse("/books/{id}/text")
    if {"", ".", ".."} & set(value.split("/")):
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
