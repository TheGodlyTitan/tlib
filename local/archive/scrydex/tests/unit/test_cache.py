"""The cache of docs/reference/cache.md, offline and with no credentials.

Nothing here opens a socket and nothing here sleeps: expiry is proven by
moving ``manager.now``, exactly as the transport's tests move its ``sleep``.
Every database lives under ``tmp_path``.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

import scrydex_v1
from scrydex_v1.cache import CacheConfig, CacheManager, CacheTier
from scrydex_v1.cache.coverage import COVERAGE_HORIZON
from scrydex_v1.cache import manager as cache
from scrydex_v1.cache.sqlite import sqlite as backend
from scrydex_v1.config import ENVIRONMENT, ScrydexConfig
from scrydex_v1.errors import CacheError, ConfigError

pytestmark = pytest.mark.anyio

CREDENTIALS = {"api_key": "k", "team_id": "t"}


@pytest.fixture(autouse=True)
def no_ambient_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """A developer's own SCRYDEX_* variables must not decide these tests."""
    for variable in ENVIRONMENT.values():
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setitem(sys.modules, "dotenv", None)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch):
    """A clock the test moves. The suite must not sleep."""

    class Clock:
        def __init__(self) -> None:
            self.t = 1_000_000.0

        def __call__(self) -> float:
            return self.t

        def advance(self, seconds: float) -> None:
            self.t += seconds

    moving = Clock()
    monkeypatch.setattr(cache, "now", moving)
    return moving


@pytest.fixture
def manager(tmp_path: Path) -> CacheManager:
    return CacheManager(CacheConfig(path=tmp_path / "cache" / "scrydex.db"))


# --- Phase 4.1: CacheConfig, and cache stops being a boolean -----------------

def test_cache_false_survives_resolution() -> None:
    assert ScrydexConfig.resolve(cache=False, **CREDENTIALS).cache is False


def test_a_default_resolve_gives_a_cache_config() -> None:
    assert ScrydexConfig.resolve(**CREDENTIALS).cache == CacheConfig()


def test_a_file_carries_a_nested_cache_block(tmp_path: Path) -> None:
    path = tmp_path / "scrydex.json"
    path.write_text(
        json.dumps({"cache": {"path": "./data/scrydex.db", "short_ttl": 3600}}),
        encoding="utf-8",
    )
    cache_config = ScrydexConfig.from_file(str(path), **CREDENTIALS).cache
    assert cache_config.short_ttl == 3600
    assert cache_config.path == (Path("./data/scrydex.db").resolve())


def test_a_misspelled_nested_key_names_cache_dot_key(tmp_path: Path) -> None:
    path = tmp_path / "scrydex.json"
    path.write_text(json.dumps({"cache": {"short_tll": 60}}), encoding="utf-8")
    with pytest.raises(ConfigError) as caught:
        ScrydexConfig.from_file(str(path), **CREDENTIALS)
    assert caught.value.field == "cache.short_tll"


def test_a_tier_override_key_that_is_a_union_tag_survives_the_message(
    tmp_path: Path,
) -> None:
    """tier_overrides holds user data in the error location, not field names."""
    path = tmp_path / "scrydex.json"
    path.write_text(
        json.dumps({"cache": {"tier_overrides": {"bool": "soon"}}}), encoding="utf-8"
    )
    with pytest.raises(ConfigError) as caught:
        ScrydexConfig.from_file(str(path), **CREDENTIALS)
    assert caught.value.field == "cache.tier_overrides.bool"


@pytest.mark.parametrize(
    "arguments",
    [{"short_ttl": 0}, {"short_ttl": -1}, {"tier_overrides": {"prices": 0}}],
)
def test_a_ttl_must_be_positive(arguments: dict) -> None:
    with pytest.raises(ValueError):
        CacheConfig(**arguments)


def test_building_a_config_touches_no_disk(tmp_path: Path) -> None:
    config = CacheConfig(path=tmp_path / "a" / "b" / "scrydex.db")
    assert config.database_path() == tmp_path / "a" / "b" / "scrydex.db"
    assert list(tmp_path.iterdir()) == []


def test_the_default_path_is_the_os_cache_directory() -> None:
    from platformdirs import user_cache_dir

    expected = Path(user_cache_dir("scrydex", appauthor=False)) / "scrydex.db"
    assert CacheConfig().path is None
    assert CacheConfig().database_path() == expected


def test_cache_config_imports_only_errors_from_the_project() -> None:
    """The edge scrydex/config.py now has must stay acyclic."""
    from scrydex_v1.cache import config as cache_config

    foreign = {
        name: value.__module__
        for name, value in vars(cache_config).items()
        if isinstance(value, type)
        and value.__module__.startswith("scrydex")
        and value.__module__ not in ("scrydex.cache.config", "scrydex.errors")
    }
    assert not foreign, foreign


# --- Phase 4.2: keys and expiry, with no database ----------------------------

def test_a_key_is_stable_under_parameter_reordering() -> None:
    first = cache.cache_key("pokemon", "cards", params={"a": 1, "b": 2})
    second = cache.cache_key("pokemon", "cards", params={"b": 2, "a": 1})
    assert first == second == "pokemon/cards?a=1&b=2"


def test_a_key_differs_when_a_parameter_does() -> None:
    first = cache.cache_key("pokemon", "cards", params={"page": 1})
    second = cache.cache_key("pokemon", "cards", params={"page": 2})
    assert first != second


def test_empty_and_none_parameters_are_dropped() -> None:
    key = cache.cache_key(
        "pokemon", "cards", "sv1-1", language=None, params={"q": "", "page": None}
    )
    assert key == "pokemon/cards/sv1-1"


def test_language_folds_in_as_an_ordinary_parameter() -> None:
    key = cache.cache_key("pokemon", "cards", "sv1-1", language="ja")
    assert key == "pokemon/cards/sv1-1?language=ja"


def test_a_page_and_a_record_are_different_keys() -> None:
    """cache.md's documented non-feature, asserted rather than commented."""
    page = cache.cache_key("pokemon", "cards", params={"page": 1, "page_size": 100})
    record = cache.cache_key("pokemon", "cards", "sv1-1")
    assert page == "pokemon/cards?page=1&page_size=100"
    assert record == "pokemon/cards/sv1-1"
    assert page != record


def test_a_domain_is_one_segment() -> None:
    with pytest.raises(ValueError):
        cache.cache_key("pokemon/cards", "cards")


def test_a_parameter_cannot_forge_a_second_parameter() -> None:
    """One ``&`` in a search term must not serve another request's body."""
    one = cache.cache_key("pokemon", "cards", params={"q": "charizard&set=sv1"})
    two = cache.cache_key("pokemon", "cards", params={"q": "charizard", "set": "sv1"})
    assert one != two


def test_a_slash_in_an_identifier_does_not_collide_with_a_segment() -> None:
    assert cache.cache_key("pokemon", "cards/sv1-1") != cache.cache_key(
        "pokemon", "cards", "sv1-1"
    )


def test_a_long_record_never_expires() -> None:
    assert cache.expires_at(CacheTier.LONG, 1000.0, CacheConfig()) is None


def test_a_short_record_expires_at_fetched_at_plus_the_ttl() -> None:
    config = CacheConfig(short_ttl=3600)
    assert cache.expires_at(CacheTier.SHORT, 1000.0, config) == 4600.0


def test_a_tier_override_beats_the_default_ttl() -> None:
    config = CacheConfig(short_ttl=3600, tier_overrides={"prices": 60})
    assert cache.expires_at(CacheTier.SHORT, 1000.0, config, "prices") == 1060.0
    assert cache.expires_at(CacheTier.SHORT, 1000.0, config, "listings") == 4600.0


def test_there_are_two_tiers() -> None:
    assert len(CacheTier) == 2
    assert {tier.value for tier in CacheTier} == {"long", "short"}


def test_no_code_path_references_the_tier_that_is_not_built() -> None:
    """D-13, over the whole of ``src/``.

    The needle is built from parts so this file is not its own
    counterexample. ``tests/`` is not scanned: stage 3's transport tests
    use the same word for a failure that clears on a retry, which has
    nothing to do with a cache tier.
    """
    needle = "trans" + "ient"
    offenders = [
        str(path)
        for path in Path(scrydex_v1.__file__).parent.rglob("*.py")
        if needle in path.read_text(encoding="utf-8").lower()
    ]
    assert not offenders, offenders
    assert needle not in [name.lower() for name in CacheTier.__members__]


# --- Phase 4.3: the SQLite backend -------------------------------------------

def test_connect_creates_the_directories_and_the_file(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b" / "c.db"
    connection = backend.connect(path)
    connection.close()
    assert path.exists()

    second = backend.connect(path)
    try:
        version = second.execute(
            "SELECT value FROM scrydex_metadata WHERE key = ?", (backend.VERSION_KEY,)
        ).fetchone()
        assert version[0] == str(backend.SCHEMA_VERSION)
    finally:
        second.close()


def test_the_journal_mode_is_wal(tmp_path: Path) -> None:
    connection = backend.connect(tmp_path / "c.db")
    try:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    finally:
        connection.close()


def test_an_unrecognised_schema_version_spares_the_records_and_the_ledger(
    tmp_path: Path,
) -> None:
    """Open question C of the database proposal, settled and asserted.

    The rule it replaces dropped ``scrydex_records`` on a version it did
    not recognise, because "the contents can be re-fetched" — which is a
    481-credit loss once the cache holds a seeded dataset. What a rebuild
    drops is the derived tables, which cost nothing: ``reindex()`` builds
    them back from the records.
    """
    path = tmp_path / "c.db"
    connection = backend.connect(path)
    connection.execute(
        "INSERT INTO scrydex_records "
        "VALUES ('pokemon/v1/cards/x', '{}', 'long', 1.0, NULL, 1)"
    )
    # Stage 5 persists its usage ledger in this same file, and a projection
    # table is the third owner. One of the two must survive and one must not.
    connection.execute("CREATE TABLE scrydex_pokemon_cards (id, payload)")
    connection.execute("INSERT INTO scrydex_pokemon_cards VALUES ('x', '{}')")
    connection.execute(
        "INSERT INTO scrydex_metadata VALUES ('usage_ledger_version', '7')"
    )
    connection.execute(
        "UPDATE scrydex_metadata SET value = '999' WHERE key = ?",
        (backend.VERSION_KEY,),
    )
    connection.commit()
    connection.close()

    rebuilt = backend.connect(path)
    try:
        counted = rebuilt.execute("SELECT COUNT(*) FROM scrydex_records")
        assert counted.fetchone()[0] == 1
        tables = rebuilt.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        read = rebuilt.execute("SELECT key, value FROM scrydex_metadata")
        rows = dict(read.fetchall())
    finally:
        rebuilt.close()

    assert rows[backend.VERSION_KEY] == str(backend.SCHEMA_VERSION)
    # The file was never replaced: an unrelated row written before the
    # rebuild is still in it.
    assert rows["usage_ledger_version"] == "7"
    # The derived table went, and nothing else did.
    assert ("scrydex_pokemon_cards",) not in tables
    assert ("scrydex_records",) in tables and ("scrydex_coverage",) in tables


def test_a_path_inside_the_installed_package_is_refused() -> None:
    inside = Path(scrydex_v1.__file__).parent / "cache" / "scrydex.db"
    with pytest.raises(CacheError) as caught:
        backend.connect(inside)
    assert caught.value.operation == "connect"


def test_a_parent_that_is_a_file_raises_a_cache_error(tmp_path: Path) -> None:
    """The portable way to prove the translation on every platform."""
    (tmp_path / "not-a-directory").write_text("x", encoding="utf-8")
    with pytest.raises(CacheError) as caught:
        backend.connect(tmp_path / "not-a-directory" / "c.db")
    assert isinstance(caught.value.__cause__, OSError)


def test_a_sqlite_error_becomes_a_cache_error() -> None:
    with pytest.raises(CacheError) as caught:
        with backend.translating("get"):
            raise sqlite3.OperationalError("no such table: scrydex_records")
    assert caught.value.operation == "get"
    assert isinstance(caught.value.__cause__, sqlite3.Error)


# --- Phase 4.4: CacheManager --------------------------------------------------

async def test_construction_opens_nothing(tmp_path: Path) -> None:
    CacheManager(CacheConfig(path=tmp_path / "cache" / "scrydex.db"))
    assert list(tmp_path.iterdir()) == []


async def test_a_round_trip_returns_the_payload_unchanged(manager) -> None:
    payload = {
        "data": {"id": "sv1-1", "prices": []},
        "_cache_metadata": {"source": "api"},
    }
    await manager.set("pokemon/cards/sv1-1", payload, tier=CacheTier.LONG)
    assert await manager.get("pokemon/cards/sv1-1") == payload
    await manager.close()


async def test_a_miss_returns_none(manager) -> None:
    assert await manager.get("pokemon/cards/absent") is None
    await manager.close()


async def test_a_short_record_expires_and_a_long_one_does_not(
    tmp_path: Path, clock
) -> None:
    manager = CacheManager(CacheConfig(path=tmp_path / "c.db", short_ttl=3600))
    await manager.set("pokemon/prices/x", {"p": 1}, tier=CacheTier.SHORT)
    await manager.set("pokemon/cards/x", {"c": 1}, tier=CacheTier.LONG)

    clock.advance(3599)
    assert await manager.get("pokemon/prices/x") == {"p": 1}

    clock.advance(2)
    assert await manager.get("pokemon/prices/x") is None
    assert await manager.get("pokemon/cards/x") == {"c": 1}
    await manager.close()


async def test_an_expired_row_stays_on_disk(tmp_path: Path, clock) -> None:
    path = tmp_path / "c.db"
    manager = CacheManager(CacheConfig(path=path, short_ttl=10))
    await manager.set("pokemon/prices/x", {"p": 1}, tier=CacheTier.SHORT)
    clock.advance(100)
    assert await manager.get("pokemon/prices/x") is None
    await manager.close()

    connection = sqlite3.connect(path)
    try:
        counted = connection.execute("SELECT COUNT(*) FROM scrydex_records")
        assert counted.fetchone()[0] == 1
    finally:
        connection.close()


async def test_a_failed_statement_in_a_batch_commits_nothing(manager) -> None:
    """Phase 11.1: the atomicity the entity rows are written under.

    The delete would succeed on its own. It must not survive a statement
    after it failing, or a record would go while the rows derived from it
    stayed — or the reverse.
    """
    await manager.set("pokemon/cards/x", {"c": 1}, tier=CacheTier.LONG)
    with pytest.raises(CacheError):
        await manager._batch(
            "test",
            [
                ("DELETE FROM scrydex_records", ()),
                ("INSERT INTO scrydex_absent VALUES (1)", ()),
            ],
        )
    assert await manager.get("pokemon/cards/x") == {"c": 1}
    await manager.close()


async def test_a_batch_reports_one_result_per_statement(manager) -> None:
    await manager.set("pokemon/cards/x", {"c": 1}, tier=CacheTier.LONG)
    results = await manager._batch(
        "test",
        [
            ("SELECT key FROM scrydex_records", ()),
            ("DELETE FROM scrydex_records WHERE key = ?", ("pokemon/cards/x",)),
        ],
    )
    assert [rows for rows, _ in results] == [[("pokemon/cards/x",)], []]
    assert [count for _, count in results][1] == 1
    await manager.close()


async def test_close_is_idempotent_and_a_call_after_it_raises(manager) -> None:
    await manager.set("pokemon/cards/x", {"c": 1}, tier=CacheTier.LONG)
    await manager.close()
    await manager.close()
    with pytest.raises(CacheError) as caught:
        await manager.get("pokemon/cards/x")
    assert caught.value.operation == "get"


# --- The disabled manager: exit criterion 7's half that can exist yet --------

async def test_a_disabled_manager_opens_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("a disabled manager opened the database")

    monkeypatch.setattr(cache.sqlite, "connect", refuse)
    manager = CacheManager(False)
    assert manager.enabled is False
    assert await manager.get("pokemon/cards/x") is None
    await manager.set("pokemon/cards/x", {"c": 1}, tier=CacheTier.LONG)
    assert await manager.get("pokemon/cards/x") is None
    assert await manager.clear() == 0
    assert await manager.stats() == {
        "records": 0,
        "size": 0,
        "hit_rate": 0.0,
        "oldest_entry": None,
    }
    assert await manager.clear(domain="pokemon") == 0
    # The dataset surface answers in the same shape it always does: no
    # rows, nothing counted, and a state that says nothing is known.
    assert await manager.reindex() == 0
    assert await manager.entity(Widget, "a") is None
    assert await manager.entities(Widget, filters={}) == ([], 0)
    unknown = await manager.coverage(resource="cards", scope="all")
    assert [one.state for one in unknown] == ["unknown"]
    await manager.close()


async def test_a_disabled_manager_still_answers_after_close() -> None:
    manager = CacheManager(False)
    await manager.close()
    assert await manager.get("pokemon/cards/x") is None


# --- Phase 4.5: clear() and stats() ------------------------------------------

@pytest.fixture
async def populated(tmp_path: Path) -> CacheManager:
    """Two domains, both tiers, several keys."""
    manager = CacheManager(CacheConfig(path=tmp_path / "c.db"))
    await manager.set("pokemon/cards/sv1-1", {"n": 1}, tier=CacheTier.LONG)
    await manager.set("pokemon/cards/sv1-2", {"n": 2}, tier=CacheTier.LONG)
    await manager.set("pokemon/prices/sv1-1", {"n": 3}, tier=CacheTier.SHORT)
    await manager.set("mtg/cards/abc", {"n": 4}, tier=CacheTier.LONG)
    await manager.set("mtg/prices/abc", {"n": 5}, tier=CacheTier.SHORT)
    return manager


async def remaining(manager: CacheManager) -> int:
    return (await manager.stats())["records"]


async def test_clear_with_no_selector_empties_the_cache(populated) -> None:
    assert await populated.clear() == 5
    assert await remaining(populated) == 0
    await populated.close()


async def test_clear_by_domain(populated) -> None:
    assert await populated.clear(domain="pokemon") == 3
    assert await populated.get("pokemon/cards/sv1-1") is None
    assert await populated.get("mtg/cards/abc") == {"n": 4}
    await populated.close()


async def test_clear_by_domain_does_not_treat_a_wildcard_as_one(
    tmp_path: Path,
) -> None:
    manager = CacheManager(CacheConfig(path=tmp_path / "c.db"))
    await manager.set("ab/cards/x", {"n": 1}, tier=CacheTier.LONG)
    assert await manager.clear(domain="a_") == 0
    assert await manager.clear(domain="a%") == 0
    assert await remaining(manager) == 1
    await manager.close()


async def test_clear_by_tier(populated) -> None:
    assert await populated.clear(tier=CacheTier.SHORT) == 2
    assert await populated.get("pokemon/prices/sv1-1") is None
    assert await populated.get("pokemon/cards/sv1-1") == {"n": 1}
    await populated.close()


async def test_clear_by_key(populated) -> None:
    assert await populated.clear(key="pokemon/cards/sv1-1") == 1
    assert await remaining(populated) == 4
    await populated.close()


async def test_two_selectors_is_a_programmer_error(populated) -> None:
    with pytest.raises(ValueError):
        await populated.clear(domain="pokemon", tier=CacheTier.SHORT)
    await populated.close()


async def test_stats_counts_what_was_written(populated, tmp_path: Path) -> None:
    stats = await populated.stats()
    assert stats["records"] == 5
    assert stats["size"] > 0
    assert stats["oldest_entry"] is not None
    await populated.close()


async def test_hit_rate_is_zero_on_a_fresh_manager_and_moves(manager) -> None:
    assert (await manager.stats())["hit_rate"] == 0.0
    assert await manager.get("pokemon/cards/absent") is None
    assert (await manager.stats())["hit_rate"] == 0.0

    await manager.set("pokemon/cards/x", {"c": 1}, tier=CacheTier.LONG)
    await manager.get("pokemon/cards/x")
    assert (await manager.stats())["hit_rate"] == 0.5
    await manager.close()


# --- Phase 11.2: keys read back, and coverage ---------------------------------

@pytest.mark.parametrize(
    "key, expected",
    [
        ("pokemon/v1/cards/sv1-1?language=en", ("cards", "sv1-1", None)),
        ("pokemon/v1/cards?language=en&page=1", ("cards", None, "all")),
        ("pokemon/cards?page=1", ("cards", None, "all")),
        (
            "pokemon/v1/expansions%2Fme6%2Fcards?page=1",
            ("cards", None, "expansion:me6"),
        ),
    ],
)
def test_a_key_reads_back_as_what_wrote_it(key: str, expected: tuple) -> None:
    """``parse_key`` is the inverse of ``cache_key``, including the escaping."""
    parts = cache.parse_key(key)
    assert parts is not None
    assert (parts.resource, parts.identifier, parts.scope) == expected


@pytest.mark.parametrize("key", ["pokemon", "", "pokemon/cards%2Fsv1-1"])
def test_a_key_shape_the_cache_cannot_read_derives_nothing(key: str) -> None:
    """``None`` rather than a guess: the record row is written either way."""
    assert cache.parse_key(key) is None


async def test_a_page_write_records_what_the_scope_covers(manager) -> None:
    await manager.set(
        "pokemon/v1/cards?language=en&page=1&page_size=100",
        {"data": [{"id": "a"}], "page": 1, "page_size": 100, "count": 1,
         "total_count": 250},
        tier=CacheTier.LONG,
    )
    found = await manager.coverage()
    assert len(found) == 1
    assert found[0].scope == "all" and found[0].language_code == "en"
    assert found[0].total_count == 250 and found[0].pages_total == 3
    assert found[0].pages_seen == 1
    assert found[0].state == "partial"
    await manager.close()


async def test_a_single_record_write_covers_nothing(manager) -> None:
    """``unknown`` is the state of a record that arrived with no scope."""
    await manager.set(
        "pokemon/v1/cards/sv1-1", {"data": {"id": "sv1-1"}}, tier=CacheTier.LONG
    )
    assert await manager.coverage() == []
    await manager.close()


async def test_a_complete_scope_goes_stale_once_the_horizon_passes(
    tmp_path: Path, clock
) -> None:
    """R4: a dataset that was whole a month ago is not said to be current."""
    manager = CacheManager(CacheConfig(path=tmp_path / "c.db"))
    await manager.set(
        "pokemon/v1/expansions?language=en&page=1&page_size=100",
        {"data": [], "page": 1, "page_size": 100, "count": 1, "total_count": 1},
        tier=CacheTier.LONG,
    )
    assert (await manager.coverage())[0].state == "complete"
    clock.advance(COVERAGE_HORIZON + 1)
    assert (await manager.coverage())[0].state == "stale"
    await manager.close()


# --- Phase 11.3: the projection, declared in the domain -----------------------


class Widget:
    """A projected model, declared here rather than imported from a domain.

    The whole of what the cache knows about an entity is these four names.
    Nothing in this test file imports a domain model, which is the same
    assertion ``test_the_cache_imports_nothing_...`` makes of the source.
    """

    __table__ = "scrydex_test_widgets"
    __key__ = ("id", "language_code")
    __columns__ = ("name",)
    __indexes__ = ("name",)


@pytest.fixture
async def projected(tmp_path: Path) -> CacheManager:
    manager = CacheManager(CacheConfig(path=tmp_path / "c.db"))
    manager.register_projection("test", "widgets", Widget)
    return manager


async def test_a_page_write_projects_a_row_per_record(projected) -> None:
    await projected.set(
        "test/v1/widgets?page=1&page_size=100",
        {
            "data": [
                {"id": "a", "language_code": "EN", "name": "one", "extra": [1]},
                {"id": "b", "language_code": "EN", "name": "two"},
            ],
            "page": 1,
            "page_size": 100,
            "count": 2,
            "total_count": 2,
        },
        tier=CacheTier.LONG,
    )
    read, total = await projected.entities(
        Widget, filters={"name": "one"}, api_version="v1"
    )
    assert total == 1
    # Every field survives, including the one no column and no model names.
    assert read[0] == {"id": "a", "language_code": "EN", "name": "one", "extra": [1]}
    await projected.close()


async def test_a_record_a_page_carried_is_addressable_by_its_id(projected) -> None:
    """Phase 11.4 at the level the cache owns: the lookup that used to miss."""
    await projected.set(
        "test/v1/widgets?page=1&page_size=100",
        {"data": [{"id": "a", "language_code": "EN", "name": "one"}], "page": 1,
         "page_size": 100, "count": 1, "total_count": 1},
        tier=CacheTier.LONG,
    )
    assert await projected.get("test/v1/widgets/a") is None
    assert await projected.entity(Widget, "a", api_version="v1") == {
        "data": {"id": "a", "language_code": "EN", "name": "one"}
    }
    await projected.close()


async def test_two_api_versions_of_one_record_do_not_collide(projected) -> None:
    """Problem 5, in the key and in the row.

    The same resource at two versions is two keys and two entity rows. One
    version's row must not be served to the other, which is what the
    version in the primary key is for.
    """
    assert cache.cache_key("pokemon", "cards", "x", version="v1") != cache.cache_key(
        "pokemon", "cards", "x", version="v2"
    )
    for version in ("v1", "v2"):
        await projected.set(
            f"test/{version}/widgets?page=1&page_size=100",
            {"data": [{"id": "a", "language_code": "EN", "name": version}],
             "page": 1, "page_size": 100, "count": 1, "total_count": 1},
            tier=CacheTier.LONG,
        )
    first = await projected.entity(Widget, "a", api_version="v1")
    second = await projected.entity(Widget, "a", api_version="v2")
    assert first is not None and second is not None
    assert first["data"]["name"] == "v1" and second["data"]["name"] == "v2"
    await projected.close()


async def test_an_unprojected_model_has_no_entity_rows(manager) -> None:
    class Plain:
        pass

    assert await manager.entity(Plain, "a") is None
    with pytest.raises(ValueError):
        await manager.entities(Plain, filters={})
    await manager.close()


async def test_a_filter_on_a_column_that_is_not_declared_is_refused(
    projected,
) -> None:
    with pytest.raises(ValueError) as caught:
        await projected.entities(Widget, filters={"colour": "red"})
    assert "colour" in str(caught.value)
    await projected.close()


async def test_clearing_a_record_clears_what_it_sourced(projected) -> None:
    key = "test/v1/widgets?page=1&page_size=100"
    await projected.set(
        key,
        {"data": [{"id": "a", "language_code": "EN", "name": "one"}], "page": 1,
         "page_size": 100, "count": 1, "total_count": 1},
        tier=CacheTier.LONG,
    )
    assert await projected.clear(key=key) == 1
    assert await projected.entity(Widget, "a", api_version="v1") is None
    await projected.close()


@pytest.mark.parametrize(
    "selector", [{"tier": CacheTier.LONG}, {"domain": "test"}]
)
async def test_every_selector_reaches_the_rows_a_record_sourced(
    projected, selector: dict
) -> None:
    """The tier and domain selectors find the entity rows by their source.

    Each one takes a different route to them — the tier through a subquery
    over the records, the domain through the key prefix — so each is
    exercised rather than assumed to follow from ``clear(key=)``.
    """
    await projected.set(
        "test/v1/widgets?page=1&page_size=100",
        {"data": [{"id": "a", "language_code": "EN", "name": "one"}], "page": 1,
         "page_size": 100, "count": 1, "total_count": 1},
        tier=CacheTier.LONG,
    )
    assert await projected.clear(**selector) == 1
    assert await projected.entity(Widget, "a", api_version="v1") is None
    await projected.close()


async def test_clearing_everything_clears_the_coverage_too(projected) -> None:
    await projected.set(
        "test/v1/widgets?page=1&page_size=100",
        {"data": [{"id": "a", "language_code": "EN", "name": "one"}], "page": 1,
         "page_size": 100, "count": 1, "total_count": 500},
        tier=CacheTier.LONG,
    )
    assert await projected.clear() == 1
    assert await projected.coverage() == []
    assert await projected.entity(Widget, "a", api_version="v1") is None
    await projected.close()


async def test_reindex_derives_the_rows_again_from_the_records(projected) -> None:
    await projected.set(
        "test/v1/widgets?page=1&page_size=100",
        {"data": [{"id": "a", "language_code": "EN", "name": "one"}], "page": 1,
         "page_size": 100, "count": 1, "total_count": 1},
        tier=CacheTier.LONG,
    )
    await projected._run("test", "DELETE FROM scrydex_test_widgets")
    assert await projected.entity(Widget, "a", api_version="v1") is None
    assert await projected.reindex() == 1
    assert await projected.entity(Widget, "a", api_version="v1") is not None
    await projected.close()


# --- Phase 11.6: the key gains its API version --------------------------------

def test_the_version_is_a_segment_of_its_own() -> None:
    assert (
        cache.cache_key("pokemon", "cards", "sv1-1", version="v1", language="en")
        == "pokemon/v1/cards/sv1-1?language=en"
    )


def test_a_schema_1_database_has_its_keys_rewritten_in_place(
    tmp_path: Path,
) -> None:
    """The one breaking change, migrated rather than rebuilt.

    Deterministic while ``v1`` is the only version a resource declares, so
    no row is dropped and no credit is spent putting the segment back.
    """
    path = tmp_path / "c.db"
    connection = backend.connect(path)
    connection.execute(
        "INSERT INTO scrydex_records "
        "VALUES ('pokemon/cards?page=1', '{}', 'long', 1.0, NULL, 1)"
    )
    connection.execute(
        "UPDATE scrydex_metadata SET value = '1' WHERE key = ?",
        (backend.VERSION_KEY,),
    )
    connection.commit()
    connection.close()

    migrated = backend.connect(path)
    try:
        keys = migrated.execute("SELECT key FROM scrydex_records").fetchall()
    finally:
        migrated.close()
    assert keys == [("pokemon/v1/cards?page=1",)]


def test_the_cache_imports_nothing_from_the_package_but_errors() -> None:
    """architecture.md's strata: cache/ is runtime, the package root is surface."""
    offenders = [
        str(path)
        for path in (Path(scrydex_v1.__file__).parent / "cache").rglob("*.py")
        if "import scrydex" in path.read_text(encoding="utf-8")
    ]
    assert not offenders, offenders


def test_nothing_in_the_cache_clears_itself() -> None:
    """cache.md: every clearing operation is the caller's."""
    source = (Path(scrydex_v1.__file__).parent / "cache").rglob("*.py")
    callers = [
        str(path)
        for path in source
        if "self.clear(" in path.read_text(encoding="utf-8")
    ]
    assert not callers, callers
