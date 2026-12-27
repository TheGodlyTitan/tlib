"""Covers both built-in stores, their keys and what an entry keeps."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from threading import Thread
import sqlite3

import pytest

from endpoint import (
    RequestValidationError,
    RequestOptions,
    MemoryCache,
    SQLiteCache,
    Response,
    Request,
)
from endpoint.cache import memory, request_key, sqlite
from endpoint.engine.entries import read_entry, write_entry
from endpoint.testing import Route


class Clock:
    """Stands in for `time` in both stores."""

    now = 1000.0

    @classmethod
    def monotonic(cls):
        return cls.now

    time = monotonic


@pytest.fixture
def ticking(monkeypatch):
    monkeypatch.setattr(Clock, "now", 1000.0)
    monkeypatch.setattr(memory, "time", Clock)
    monkeypatch.setattr(sqlite, "time", Clock)
    return Clock


@pytest.fixture(params=["memory", "sqlite"])
def build(request, ticking, tmp_path):
    """Return a builder of one kind of store, closed after the test."""
    opened = []

    def builder(**options):
        if request.param == "memory":
            return MemoryCache(**options)
        opened.append(SQLiteCache(str(tmp_path / "cache.db"), **options))
        return opened[-1]
    yield builder
    for store in opened:
        store.close()


# ── Stores ───────────────────────────────────────────────────────────────────

def test_an_entry_is_kept_replaced_and_removed(build):
    store = build()
    assert store.get("a") is None
    store.set("a", b"1")
    store.set("b", b"\x00\xff")
    store.set("a", b"2")
    assert (store.get("a"), store.get("b")) == (b"2", b"\x00\xff")

    store.delete("a")
    store.delete("a")
    assert (store.get("a"), store.get("b")) == (None, b"\x00\xff")


def test_clearing_removes_every_entry(build):
    store = build()
    store.set("a", b"1")
    store.set("b", b"2")
    store.clear()
    assert (store.get("a"), store.get("b")) == (None, None)


@pytest.mark.parametrize("options, ttl, seconds", [
    ({}, None, 300), ({"default_ttl": 5}, None, 5), ({"default_ttl": 5}, 9, 9),
])
def test_an_entry_lives_for_its_time_and_no_longer(
    build, ticking, options, ttl, seconds,
):
    store = build(**options)
    store.set("a", b"1", ttl=ttl)
    ticking.now += seconds
    assert store.get("a") == b"1"
    ticking.now += 1
    assert store.get("a") is None


@pytest.mark.parametrize("options, ttl", [({}, 0), ({"default_ttl": 0}, None)])
def test_zero_seconds_means_no_limit(build, ticking, options, ttl):
    store = build(**options)
    store.set("a", b"1", ttl=ttl)
    ticking.now += 10 ** 9
    assert store.get("a") == b"1"


def test_an_expired_entry_is_removed_when_it_is_read(ticking, tmp_path):
    held = MemoryCache(default_ttl=1)
    kept = SQLiteCache(str(tmp_path / "cache.db"), default_ttl=1)
    for store in (held, kept):
        store.set("a", b"1")
    ticking.now += 2
    assert (held.get("a"), kept.get("a")) == (None, None)

    rows = kept.connection.execute("SELECT COUNT(*) FROM response_cache")
    assert (len(held), rows.fetchone()) == (0, (0,))
    kept.close()


def test_two_threads_may_expire_the_same_entry(monkeypatch):
    """The other thread removes it between this one's read and its delete."""
    store = MemoryCache()

    class Racing:
        @staticmethod
        def monotonic():
            store.store.clear()
            return 10.0

    store.store["a"] = (b"1", 5.0)
    monkeypatch.setattr(memory, "time", Racing)
    assert store.get("a") is None


def test_a_memory_entry_stored_as_the_old_one_expires_is_kept(monkeypatch):
    """The other thread stores between the read and the check."""
    store = MemoryCache()

    class Racing:
        @staticmethod
        def monotonic():
            monkeypatch.setattr(memory, "time", Clock)
            store.set("a", b"new")
            return Clock.now

    store.store["a"] = (b"old", 5.0)
    monkeypatch.setattr(memory, "time", Racing)
    assert store.get("a") is None
    assert store.get("a") == b"new"


def test_a_memory_entry_cannot_be_stored_between_check_and_removal():
    store = MemoryCache()
    rival = Thread(target=store.set, args=("a", b"new"))

    class Racing(dict):
        reads = 0

        def get(self, key):
            found = super().get(key)
            self.reads += 1
            if self.reads == 2:  # the check before the removal
                rival.start()
                rival.join(0.2)  # a lock holds it back until the removal
            return found

    store.store = Racing(a=(b"old", 0.0))
    assert store.get("a") is None
    rival.join()
    assert store.get("a") == b"new"


def test_a_sqlite_entry_stored_as_the_old_one_expires_is_kept(ticking):
    store = SQLiteCache(":memory:", default_ttl=1)
    store.set("a", b"old")
    ticking.now += 2

    class Racing:
        """Stores a fresh entry once the old one has been read."""

        def __init__(self, lock):
            self.lock = lock

        def __enter__(self):
            self.lock.acquire()

        def __exit__(self, *error):
            self.lock.release()
            store._lock = self.lock
            store.set("a", b"new")

    store._lock = Racing(store._lock)
    assert store.get("a") is None
    assert store.get("a") == b"new"
    store.close()


@pytest.mark.parametrize("build_shared", [
    MemoryCache, lambda: SQLiteCache(":memory:"),
], ids=["memory", "sqlite"])
def test_threads_may_share_one_store(build_shared):
    store = build_shared()

    def work(worker):
        for at in range(200):
            store.set(f"{worker}-{at % 5}", b"%d" % worker)
            assert store.get(f"{worker}-{at % 5}") == b"%d" % worker
            store.delete(f"{worker}-{(at + 1) % 5}")

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(work, range(8)))
    if isinstance(store, SQLiteCache):
        store.close()


def test_a_sqlite_store_survives_being_reopened(tmp_path):
    path  = str(tmp_path / "cache.db")
    first = SQLiteCache(path)
    first.set("a", b"1")
    first.close()

    second = SQLiteCache(path)
    assert second.get("a") == b"1"
    second.close()


@pytest.mark.parametrize("remove", [
    lambda store: store.delete("a"),
    lambda store: store.clear(),
], ids=["delete", "clear"])
def test_a_removal_survives_reopening_a_sqlite_store(tmp_path, remove):
    path  = str(tmp_path / "cache.db")
    first = SQLiteCache(path)
    first.set("a", b"1")
    remove(first)
    first.close()

    second = SQLiteCache(path)
    assert second.get("a") is None
    second.close()


def test_closing_waits_for_the_call_in_progress(tmp_path):
    store  = SQLiteCache(str(tmp_path / "cache.db"))
    closer = Thread(target=store.close)
    with store._lock:
        closer.start()
        closer.join(0.2)
        assert closer.is_alive()
    closer.join()


@pytest.mark.parametrize("write", [
    lambda store: store.set("b", b"2"),
    lambda store: store.delete("a"),
    lambda store: store.clear(),
], ids=["set", "delete", "clear"])
def test_a_failed_commit_leaves_no_transaction_open(tmp_path, write):
    path  = str(tmp_path / "cache.db")
    store = SQLiteCache(path)
    store.set("a", b"1")
    store.connection.execute("PRAGMA busy_timeout=50")
    other = sqlite3.connect(path, isolation_level=None)
    other.execute("BEGIN")
    other.execute("SELECT * FROM response_cache").fetchall()
    with pytest.raises(sqlite3.OperationalError):
        write(store)
    other.execute("COMMIT")
    other.close()
    assert not store.connection.in_transaction
    assert (store.get("a"), store.get("b")) == (b"1", None)
    store.close()


def test_a_sqlite_store_has_a_path_of_its_own(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    SQLiteCache().close()
    assert (tmp_path / ".endpoint_cache.db").exists()


# ── Keys ─────────────────────────────────────────────────────────────────────

BASE = Request("GET", "https://a.test/x", (("q", "1"),), {"Accept": "a"})


@pytest.mark.parametrize("other", [
    Request("HEAD", "https://a.test/x", (("q", "1"),), {"Accept": "a"}),
    Request("GET", "https://b.test/x", (("q", "1"),), {"Accept": "a"}),
    Request("GET", "https://a.test/x", (("q", "2"),), {"Accept": "a"}),
    Request("GET", "https://a.test/x", (("r", "1"),), {"Accept": "a"}),
    Request("GET", "https://a.test/x", (("q", "1"),), {"Accept": "b"}),
    Request("GET", "https://a.test/x", (("q", "1"),), {"Prefer": "a"}),
    BASE.with_headers({"Authorization": "Bearer other"}),
    BASE.with_headers({"X-Tenant": "other"}),
    BASE.with_params([("q", "1")]),
    Request("GET", "https://a.test/x", (("q", "1&r=2"),), {"Accept": "a"}),
])
def test_any_part_of_a_request_gives_another_key(other):
    assert request_key(other) != request_key(BASE)


def test_order_and_header_case_do_not_change_a_key():
    first = Request(
        "GET", "https://a.test/x", (("a", "1"), ("b", "2")),
        {"Accept": "a", "Prefer": "b"},
    )
    second = Request(
        "GET", "https://a.test/x", (("b", "2"), ("a", "1")),
        {"prefer": "b", "ACCEPT": "a"},
    )
    assert request_key(first) == request_key(second)


def test_a_key_of_text_alone_is_the_one_entries_are_stored_under():
    assert request_key(BASE) == (
        "23cee96e552a2e7b4155ca66afec9464a2b2cb4e20900d1f9d8325bcf21a949c"
    )


def test_bytes_that_are_not_utf_8_have_keys_of_their_own():
    keys = {
        request_key(Request("GET", "https://a.test/x", (("q", value),)))
        for value in (b"caf\xe9", b"caf\xe8", b"caf", "636166")
    }
    assert len(keys) == 4


@pytest.mark.parametrize("given", ["client", "call"])
def test_a_query_value_of_bytes_is_cached_and_revalidated(mode, given):
    params    = {"q": b"caf\xe9"}
    transport = mode.mock(
        Route("GET", "/x", 200, b'{"n": 1}', {
            "ETag": '"1"', "Content-Type": "application/json",
        }),
        Route("GET", "/x", 304),
    )
    library   = mode.library(transport, {
        "cache": MemoryCache(), "params": params if given == "client" else None,
    })
    options   = RequestOptions(params=params) if given == "call" else None
    for _ in range(2):
        assert mode.run(
            lambda: library.request("GET", "/x", dict, options=options),
        ) == {"n": 1}
    assert transport.last.headers["if-none-match"] == '"1"'


def test_the_order_of_a_repeated_parameter_changes_a_key():
    first  = Request("GET", "https://a.test/x", (("a", "1"), ("a", "2")))
    second = Request("GET", "https://a.test/x", (("a", "2"), ("a", "1")))
    assert request_key(first) != request_key(second)


def test_a_key_shows_no_credential():
    signed = BASE.with_headers({"Authorization": "s3cr3t"})
    key    = request_key(signed)
    assert "s3cr3t" not in key
    assert len(key) == 64


@pytest.mark.parametrize("value", [None, 5])
def test_an_added_header_that_is_not_text_is_refused(value):
    with pytest.raises(RequestValidationError, match="'X-Key' must be text"):
        BASE.with_headers({"X-Key": value})


# ── Entries ──────────────────────────────────────────────────────────────────

def test_an_entry_gives_back_the_response_without_its_cookies():
    headers  = {"ETag": '"v1"', "Set-Cookie": "sid=s3cr3t", "X-Page": "2"}
    stored   = write_entry(Response(200, headers, b"\x00\xff"))
    response = read_entry(stored)
    assert b"s3cr3t" not in stored
    assert response == Response(200, {"etag": '"v1"', "x-page": "2"}, b"\x00\xff")


@pytest.mark.parametrize("stored", [
    None, b"", b"\xff", b"[]", b"{}", b'{"headers": 1, "content": ""}',
    b'{"headers": {"etag": "a"}}', b'{"headers": {"etag": "a"}, "content": "?"}',
    b'{"headers": {}, "content": ""}',
    # Written before entries said their format.
    b'{"headers": {"etag": "a"}, "content": ""}',
])
def test_an_entry_that_cannot_be_used_reads_as_absent(stored):
    assert read_entry(stored) is None


LEGACY = b'{"format": 3, "headers": {"etag": "a"}, "content": "AP8K"}'
"""As written before a body was stored as it is, holding ``00 ff 0a``."""


@pytest.mark.parametrize("body", [
    b"", b"\n", b"\x00\xff\n{}\r\n", b" ", bytes(range(256)) * 40,
])
def test_an_entry_stores_the_body_as_it_is(body):
    stored = write_entry(Response(200, {"ETag": "a", "X-Note": "a\nb\u00e9"}, body))
    assert stored.endswith(b"\n" + body)
    assert len(stored) < len(body) + 120
    read = read_entry(stored)
    assert read == Response(200, {"etag": "a", "x-note": "a\nb\u00e9"}, body)
    assert type(read.content) is bytes


def test_an_entry_written_with_its_body_in_base64_is_still_read():
    assert read_entry(LEGACY) == Response(200, {"etag": "a"}, b"\x00\xff\n")
    assert read_entry(LEGACY.replace(b"3", b"2", 1)) is None


@pytest.mark.parametrize("damage", [
    lambda entry: entry[:-1],
    lambda entry: entry + b"x",
    lambda entry: entry.replace(b"\n", b"", 1),
    lambda entry: entry[1:],
    lambda entry: entry.replace(b'"size"', b'"length"'),
    lambda entry: entry.replace(b'"format": 3', b'"format": 2'),
    lambda entry: entry.replace(b'"etag"', b'"gate"'),
    lambda entry: b"[]" + entry[entry.index(b"\n"):],
], ids=["cut", "longer", "joined", "headless", "sizeless", "old", "untagged", "list"])
def test_a_damaged_entry_reads_as_absent(damage):
    entry = write_entry(Response(200, {"ETag": "a"}, b"body"))
    assert read_entry(entry) is not None
    assert read_entry(damage(entry)) is None


def test_an_entry_of_the_previous_format_is_fetched_anew(mode):
    """It may hold another user's page, stored under this user's key."""
    held = {}

    class Store(MemoryCache):
        def set(self, key, value, ttl=None):
            held[key] = value
            super().set(key, value, ttl)

    cache     = Store()
    route     = Route.json("GET", "/me", {"id": 1}, headers={"ETag": '"1"'})
    transport = mode.mock(route, route, route)
    library   = mode.library(transport, {"cache": cache})

    def ask():
        mode.run(lambda: library.request("GET", "/me", dict))
        return "If-None-Match" in transport.last.headers

    assert [ask(), ask()] == [False, True]
    [(key, value)] = held.items()
    cache.set(key, value.replace(b'"format": 3', b'"format": 2'))
    assert ask() is False


def test_the_body_of_a_get_is_part_of_its_key():
    first, second, bare = (
        request_key(Request("GET", "https://api.test/search", content=body))
        for body in (b'{"q": "a"}', b'{"q": "b"}', None)
    )
    assert len({first, second, bare}) == 3
