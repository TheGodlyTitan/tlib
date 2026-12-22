"""Keys, expiry and the async surface over the backend.

The cache's half of SPEC.md's request path: a lookup before the usage
manager is reached, and a raw write before anything tries to validate. The
payload stored here has not been through a model and may never parse — it
was still paid for.
"""

from __future__ import annotations

import asyncio
import json
import math
import sqlite3
import time
from typing import Any, NamedTuple, Sequence
from urllib.parse import parse_qsl, quote, unquote, urlencode

from ..errors import CacheError
# Aliased: ``entities`` is also a method of CacheManager below, and a
# class-scope annotation would resolve to the method rather than the
# module. The module is the projection machinery; the method reads rows.
from . import entities as projections
from .sqlite import sqlite
from .config import CacheConfig, CacheTier
from .coverage import COVERAGE_HORIZON, Coverage, CoverageState

__all__ = ("CacheManager", "KeyParts", "cache_key", "expires_at", "now", "parse_key")

# One statement and its parameters: a tuple for ``execute``, a list of
# tuples for ``executemany``. Both forms go through the same batch.
Parameters = tuple[Any, ...] | list[tuple[Any, ...]]
Statement = tuple[str, Parameters]

# A module-level reference the tests replace, exactly as the transport holds
# its ``sleep``. Expiry is proven by moving the clock, never by sleeping.
now = time.time

_SELECT = (
    "SELECT payload FROM scrydex_records "
    "WHERE key = ? AND (expires_at IS NULL OR expires_at > ?)"
)
_INSERT = (
    "INSERT OR REPLACE INTO scrydex_records "
    "(key, payload, tier, fetched_at, expires_at, schema_version) "
    "VALUES (?, ?, ?, ?, ?, ?)"
)
_COVERAGE_UPSERT = (
    "INSERT INTO scrydex_coverage (domain, resource, api_version, "
    "language_code, scope, total_count, pages_total, first_seen, last_checked) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
    "ON CONFLICT (domain, resource, api_version, language_code, scope) "
    "DO UPDATE SET total_count = excluded.total_count, "
    "pages_total = excluded.pages_total, last_checked = excluded.last_checked"
)
_COVERAGE_SELECT = (
    "SELECT domain, resource, api_version, language_code, scope, total_count, "
    "pages_total, first_seen, last_checked FROM scrydex_coverage"
)
# Pages of one scope share the key up to the page number, because the
# query string is sorted and ``page`` sorts before ``page_size``.
_PAGES_SEEN = "SELECT COUNT(*) FROM scrydex_records WHERE substr(key, 1, ?) = ?"

# How many record rows a reindex holds in memory at once. A seeded cache is
# hundreds of megabytes of payloads and must not be read in one go.
_REINDEX_BATCH = 200


def cache_key(
    domain: str,
    resource: str,
    identifier: str | None = None,
    *,
    version: str | None = None,
    language: str | None = None,
    params: dict[str, Any] | None = None,
) -> str:
    """``domain/version/resource/identifier?k=v&k=v``, parameters sorted.

    Language folds in as an ordinary parameter, so one rule covers it. A
    collection page omits the identifier and carries its identity in the
    parameters, which is why ``pokemon/v1/cards?page=1`` and
    ``pokemon/v1/cards/sv1-1`` are different keys and neither populates
    the single-record lookups of a page — the page is still answered by its
    own row, and the records inside it by their entity rows.

    The version is a segment of its own because without it two API
    versions of one resource collide on every key, and the row served is
    whichever was written last. It is optional only so that a key built for
    something that has no version — a test, a probe — does not have to
    invent one.
    """
    if "/" in domain:
        # The domain is the first segment, which is the whole mechanism
        # behind clear(domain=) and the reason records needs no domain column.
        raise ValueError(f"a domain is one segment, and {domain!r} is not")

    # The domain is rejected rather than escaped because it is a
    # declaration; a resource and an identifier carry caller data, so a
    # slash, an ``&`` or a ``?`` in one is escaped instead of refused.
    key = f"{domain}/{version}" if version else domain
    key = f"{key}/{quote(resource, safe='')}"
    if identifier:
        key = f"{key}/{quote(identifier, safe='')}"

    merged = {"language": language, **(params or {})}
    pairs = sorted(
        (str(name), str(value))
        for name, value in merged.items()
        if value is not None and str(value) != ""
    )
    # urlencode, so a value carrying ``&`` or ``=`` cannot forge a second
    # parameter and collide two different requests onto one key.
    query = urlencode(pairs)
    return f"{key}?{query}" if query else key


class KeyParts(NamedTuple):
    """What a key says about the response stored under it.

    ``scope`` is ``None`` for a single record, ``all`` for a resource's own
    collection and ``expansion:<id>`` for a sub-resource collection.
    Reading it back off the key rather than taking it as an argument is
    what makes a row written by any route — a resource, a test fixture, a
    seeding script — covered by the same bookkeeping.
    """

    domain: str
    api_version: str
    resource: str
    identifier: str | None
    scope: str | None
    params: dict[str, str]


def parse_key(key: str) -> KeyParts | None:
    """The inverse of :func:`cache_key`, or ``None`` for a key it cannot read.

    ``None`` rather than an exception: a key shape this does not recognise
    simply gets no derived rows, and the record row — the thing that was
    paid for — is written either way.
    """
    path, _, query = key.partition("?")
    domain, _, tail = path.partition("/")
    if not tail:
        return None
    segments = tail.split("/")
    # A version segment is ``v`` and digits, which no resource name is.
    version = segments.pop(0) if _is_version(segments[0]) else ""
    if not segments or len(segments) > 2:
        return None
    collection = unquote(segments[0])
    identifier = unquote(segments[1]) if len(segments) == 2 else None
    parts = collection.split("/")
    if len(parts) == 1:
        resource, scope = parts[0], "all"
    elif len(parts) == 3 and parts[0] == "expansions":
        # expansions/{id}/cards — a collection of one resource served at
        # another's path, which is exactly a scope of the first.
        resource, scope = parts[2], f"expansion:{parts[1]}"
    else:
        return None
    return KeyParts(
        domain,
        version,
        resource,
        identifier,
        None if identifier else scope,
        dict(parse_qsl(query)),
    )


def _is_version(segment: str) -> bool:
    return len(segment) > 1 and segment[0] == "v" and segment[1:].isdigit()


def _page_envelope(payload: Any) -> tuple[int, int] | None:
    """``(total_count, page_size)`` if this payload is a page, else ``None``.

    A page envelope is a *structural* shape and not a domain one — it is
    ``PaginatedResponse`` in models.md's terms, the same exception that
    lets ``Image`` be shared — which is why the cache is allowed to
    recognise one without knowing what is inside it.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        return None
    total, size = payload.get("total_count"), payload.get("page_size")
    if not isinstance(total, int) or not isinstance(size, int) or size <= 0:
        return None
    return total, size


def _page_prefix(
    domain: str, version: str, resource: str, scope: str, language: str
) -> str:
    """The key every page of one scope starts with, up to the page number.

    Built with :func:`cache_key` rather than by hand, so the escaping and
    the parameter order are the ones the stored keys were written under and
    cannot drift from them.
    """
    collection = resource
    if scope != "all":
        inside = scope.removeprefix("expansion:")
        collection = f"expansions/{inside}/{resource}"
    probe = cache_key(
        domain,
        collection,
        version=version or None,
        language=language or None,
        params={"page": 0},
    )
    return probe[: probe.index("page=0") + len("page=")]


def _state(
    pages_seen: int, pages_total: int | None, last_checked: float
) -> CoverageState:
    """Four states from three numbers, and no fifth case to get wrong."""
    if not pages_total or not pages_seen:
        return CoverageState.UNKNOWN
    if pages_seen < pages_total:
        return CoverageState.PARTIAL
    if now() - last_checked > COVERAGE_HORIZON:
        return CoverageState.STALE
    return CoverageState.COMPLETE


def expires_at(
    tier: CacheTier,
    fetched_at: float,
    config: CacheConfig,
    resource: str | None = None,
) -> float | None:
    """When a record written now stops being servable. ``None`` never.

    One function, so the policy a tier declares is stated in one place.
    Which tier a resource belongs to is the resource's own declaration.
    """
    if tier is CacheTier.LONG:
        return None
    return fetched_at + config.tier_overrides.get(
        resource or "", config.short_ttl
    )


class CacheManager:
    """One flag, one implementation. A falsy ``cache`` disables it.

    Every signature is the same whether the cache is on or off: a disabled
    manager misses on every key, writes nothing, opens no connection and
    creates no directory.

    ``__init__`` performs no I/O — the connection opens on first use — so
    constructing a client touches no disk.
    """

    def __init__(self, cache: CacheConfig | bool) -> None:
        if cache is True:
            cache = CacheConfig()
        self._config: CacheConfig | None = cache if cache else None
        self._connection: sqlite3.Connection | None = None
        self._closed = False
        # ponytail: one lock serialises the cache process-wide. A connection
        # per operation is the upgrade if anything ever measures it.
        self._lock = asyncio.Lock()
        self._hits = 0
        self._misses = 0
        # Which model projects the records of which resource, registered by
        # the resources themselves. The cache holds the declarations and
        # never the domain: no import, no field name, no table of its own.
        self._projections: dict[tuple[str, str], type[Any]] = {}

    @property
    def enabled(self) -> bool:
        return self._config is not None

    def register_projection(
        self, domain: str, resource: str, model: type[Any]
    ) -> None:
        """Declare which model projects this resource's records, if any.

        Called by a resource when it is constructed, so every write that
        goes through a client — and every read that comes back out of one —
        sees the projection, and a cache built by hand simply has none.
        """
        if projections.declared(model) is not None:
            self._projections[(domain, resource)] = model

    async def get(self, key: str) -> Any | None:
        """The decoded payload, or ``None`` for a miss or an expired row.

        An expired row is a miss and stays on disk until it is overwritten
        or cleared: no sweeper, no eviction policy and no size cap.
        """
        if self._config is None:
            return None
        rows, _ = await self._run("get", _SELECT, (key, now()))
        if not rows:
            self._misses += 1
            return None
        self._hits += 1
        try:
            return json.loads(rows[0][0])
        except ValueError as exc:
            raise CacheError(
                f"cache get failed: {key} holds a payload that is not JSON",
                operation="get",
            ) from exc

    async def set(
        self,
        key: str,
        payload: Any,
        *,
        tier: CacheTier,
        resource: str | None = None,
    ) -> None:
        """Store a decoded body, before anything has tried to validate it.

        The stored unit is the decoded body re-serialised: every value
        survives, byte-identity does not. ``_cache_metadata`` is stored
        with the rest, because the transport deliberately does not strip it.

        The entity and coverage rows a response implies are written in the
        same transaction, so the record and everything derived from it land
        together or not at all. The record stays authoritative: nothing
        writes an entity row from any other source, which is why there is
        no second source of truth to keep in step.
        """
        if self._config is None:
            return
        fetched = now()
        statements: list[Statement] = [
            (
                _INSERT,
                (
                    key,
                    json.dumps(payload),
                    CacheTier(tier).value,
                    fetched,
                    expires_at(tier, fetched, self._config, resource),
                    sqlite.SCHEMA_VERSION,
                ),
            ),
            *self._derived(key, payload, fetched),
        ]
        await self._batch("set", statements)

    def _derived(
        self, key: str, payload: Any, fetched: float
    ) -> list[Statement]:
        """Everything a response implies beyond the record row itself.

        In the same batch as the record, so the two cannot disagree. A key
        this cannot read, or a payload that is not a page, simply implies
        nothing.
        """
        parts = parse_key(key)
        if parts is None:
            return []
        statements = self._entities(parts, key, payload, fetched)
        if parts.scope is None:
            return statements
        envelope = _page_envelope(payload)
        if envelope is None:
            return statements
        total_count, page_size = envelope
        return [
            *statements,
            (
                _COVERAGE_UPSERT,
                (
                    parts.domain,
                    parts.resource,
                    parts.api_version,
                    parts.params.get("language", ""),
                    parts.scope,
                    total_count,
                    math.ceil(total_count / page_size),
                    fetched,
                    fetched,
                ),
            )
        ]

    def _ensure(self, model: type[Any]) -> list[Statement]:
        """The DDL a model's tables need, in front of every batch using them.

        This is what keeps the two Pokémon table names out of the cache
        backend: an entity table is declared by a model and created the
        first time anything touches it — a read included, so a filter
        against a cache nothing has written yet answers with no rows
        instead of "no such table".

        Emitted every time rather than remembered. ``IF NOT EXISTS``
        makes it a no-op and it costs about 4.7 ms of the 23 ms a 100-card
        page write takes — measured — against a network round trip of
        100 ms or more. A remembered flag would be wrong in exactly the
        case that matters: a batch that rolled back would leave the manager
        believing in a table it had not created, turning one momentary
        failure into a permanent one. That is a bad trade for 4.7 ms.
        """
        return [(sql, ()) for sql in projections.schema(model)]

    def _entities(
        self, parts: KeyParts, key: str, payload: Any, fetched: float
    ) -> list[Statement]:
        """The entity upserts one response implies, with their tables."""
        model = self._projections.get((parts.domain, parts.resource))
        if model is None:
            return []
        rows = projections.project(
            model,
            payload,
            source_key=key,
            api_version=parts.api_version,
            fetched_at=fetched,
        )
        statements = self._ensure(model)
        grouped: dict[tuple[str, tuple[str, ...]], list[tuple[Any, ...]]] = {}
        for row in rows:
            grouped.setdefault((row.table, row.columns), []).append(row.values)
        for (table, columns), values in grouped.items():
            placeholders = ", ".join("?" * len(columns))
            statements.append(
                (
                    f"INSERT OR REPLACE INTO {table} ({', '.join(columns)}) "
                    f"VALUES ({placeholders})",
                    values,
                )
            )
        return statements

    async def entity(
        self,
        model: type[Any],
        identifier: str,
        *,
        api_version: str = "",
        language: str | None = None,
    ) -> Any | None:
        """One record, out of the entity rows, in the shape the API sent it.

        Wrapped in its ``data`` envelope, because what comes back has to be
        the payload a resource would have validated — one validation path,
        whichever route found the record.

        A ``language`` of ``None`` matches any: a caller who named no
        language is asking for the record, not for a translation of it, and
        the language code is matched case-insensitively because the key
        says ``language=en`` where the record says ``EN``.

        A model that declares no projection has no entity rows and misses
        here, which is what makes this step invisible to the resources that
        are served one record per request.
        """
        projection = projections.declared(model)
        if projection is None:
            return None
        found, _ = await self.entities(
            model,
            filters={projection.key[0]: identifier, "language_code": language},
            api_version=api_version,
            limit=1,
        )
        return {"data": found[0]} if found else None

    async def entities(
        self,
        model: type[Any],
        *,
        filters: dict[str, Any],
        api_version: str = "",
        sort: str | None = None,
        descending: bool = False,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        """The records matching a filter, and how many matched in total.

        The records come back reassembled — payload plus the references
        re-inlined — so a caller validates the same dict the page would
        have given them. The total is the count before paging, which is
        what makes a local answer able to say how much it left behind.

        ``filters`` and ``sort`` name declared columns. A name that is not
        one is a ``ValueError`` rather than a query that quietly matches
        nothing, for the reason ``_page_params`` refuses an unknown
        parameter: the API ignores what it does not recognise, and this must
        not learn the habit.
        """
        projection = projections.declared(model)
        if projection is None:
            raise ValueError(f"{model.__name__} declares no entity table")
        if self._config is None:
            return [], 0

        allowed = set(projections.columns(projection))
        named = [name for name in (*filters, *( [sort] if sort else [] )) if name]
        unknown = [name for name in named if name not in allowed]
        if unknown:
            raise ValueError(
                f"{model.__name__}: {unknown} is not a column of "
                f"{projection.table}; it declares {sorted(allowed)}"
            )

        clauses = [f"{projections.API_VERSION} = ?"]
        parameters: list[Any] = [api_version]
        for name, value in filters.items():
            if value is None:
                continue
            # An enum member filters as its value, so a caller may pass
            # CardRarity.RARE_HOLO or the string and get the same rows.
            parameters.append(getattr(value, "value", value))
            collate = " COLLATE NOCASE" if name == "language_code" else ""
            clauses.append(f"{name} = ?{collate}")
        where = " AND ".join(clauses)

        order = ""
        if sort:
            order = f" ORDER BY {sort} {'DESC' if descending else 'ASC'}"
        window = ""
        if limit is not None:
            window = " LIMIT ? OFFSET ?"

        # The payload first and then one column per reference, which is the
        # order ``_references`` and the reassembly below both read them in.
        selected = ", ".join(
            (
                projections.PAYLOAD,
                *(column for column, _ in projection.references.values()),
            )
        )
        reads: list[Statement] = [
            *self._ensure(model),
            (
                f"SELECT {selected} FROM {projection.table} "
                f"WHERE {where}{order}{window}",
                (*parameters, *((limit, offset) if limit is not None else ())),
            ),
            (
                f"SELECT COUNT(*) FROM {projection.table} WHERE {where}",
                tuple(parameters),
            ),
        ]
        results = await self._batch("entities", reads)
        rows, total = results[-2][0], int(results[-1][0][0][0])
        if not rows:
            return [], total

        inlined = await self._references(projection, rows, api_version)
        records = [
            projections.reassemble(
                row[0],
                {
                    field: inlined[field].get(row[position + 1])
                    for position, field in enumerate(projection.references)
                    if row[position + 1] is not None
                },
            )
            for row in rows
        ]
        return records, total

    async def _references(
        self,
        projection: projections.Projection,
        rows: list[Any],
        api_version: str,
    ) -> dict[str, dict[str, Any]]:
        """The referenced records the rows point at, one query per reference.

        One query rather than one per row: a page of a hundred cards from
        the same expansion would otherwise read that expansion a hundred
        times.
        """
        inlined: dict[str, dict[str, Any]] = {}
        for position, (field, (_, referenced)) in enumerate(
            projection.references.items()
        ):
            inner = projections.declared(referenced)
            wanted = {row[position + 1] for row in rows if row[position + 1]}
            inlined[field] = {}
            if inner is None or not wanted:
                continue
            placeholders = ", ".join("?" * len(wanted))
            found, _ = await self._run(
                "entities",
                f"SELECT {inner.key[0]}, {projections.PAYLOAD} FROM {inner.table} "
                f"WHERE {inner.key[0]} IN ({placeholders}) "
                f"AND {projections.API_VERSION} = ?",
                (*wanted, api_version),
            )
            inlined[field] = {
                identity: json.loads(payload) for identity, payload in found
            }
        return inlined

    async def reindex(self) -> int:
        """Drop every entity table and derive it again from the records.

        The repair, and the reason an existing database gains the index
        without spending a credit: entity rows are *derived*, so they can
        always be thrown away and rebuilt from the responses that were paid
        for. Returns how many rows were written.

        The records are read in batches rather than all at once, because a
        seeded cache is hundreds of megabytes and a reindex must not need
        all of it in memory.
        """
        if self._config is None:
            return 0
        await self._batch(
            "reindex",
            [(f"DROP TABLE IF EXISTS {table}", ()) for table in self._tables()],
        )

        written, after = 0, ""
        while True:
            rows, _ = await self._run(
                "reindex",
                "SELECT key, payload, fetched_at FROM scrydex_records "
                "WHERE key > ? ORDER BY key LIMIT ?",
                (after, _REINDEX_BATCH),
            )
            if not rows:
                return written
            statements: list[Statement] = []
            for key, payload, fetched in rows:
                parts = parse_key(key)
                if parts is None:
                    continue
                batch = self._entities(parts, key, json.loads(payload), fetched)
                written += sum(
                    len(parameters)
                    for _, parameters in batch
                    if isinstance(parameters, list)
                )
                statements += batch
            if statements:
                await self._batch("reindex", statements)
            after = rows[-1][0]

    async def coverage(
        self,
        *,
        domain: str | None = None,
        resource: str | None = None,
        language: str | None = None,
        scope: str | None = None,
    ) -> list[Coverage]:
        """What the local dataset covers, one :class:`Coverage` per scope.

        ``pages_seen`` and ``records_held`` are counted here rather than
        stored, so neither can drift from the rows it describes. Asking
        about one named scope always answers: a scope nothing has been
        recorded for comes back ``unknown`` rather than missing, because
        "nothing is known about this" is the answer a caller needs and an
        empty list is the answer they would misread.
        """
        selectors = {
            "domain": domain,
            "resource": resource,
            "language_code": language,
            "scope": scope,
        }
        given = {name: value for name, value in selectors.items() if value is not None}
        if self._config is None:
            return self._unrecorded(given)
        where = " AND ".join(f"{name} = ?" for name in given)
        rows, _ = await self._run(
            "coverage",
            f"{_COVERAGE_SELECT} WHERE {where}" if where else _COVERAGE_SELECT,
            tuple(given.values()),
        )
        if not rows:
            return self._unrecorded(given)
        return [await self._coverage_of(row) for row in rows]

    def _unrecorded(self, given: dict[str, str]) -> list[Coverage]:
        """The ``unknown`` answer to a question about one named scope."""
        if not {"resource", "scope"} <= given.keys():
            return []
        return [
            Coverage(
                domain=given.get("domain", ""),
                resource=given["resource"],
                api_version=given.get("api_version", ""),
                language_code=given.get("language_code", ""),
                scope=given["scope"],
                state=CoverageState.UNKNOWN,
            )
        ]

    async def _coverage_of(self, row: tuple[Any, ...]) -> Coverage:
        """One stored row, with the counted figures filled in."""
        domain, resource, version, language, scope, total, pages_total = row[:7]
        first_seen, last_checked = row[7:]
        prefix = _page_prefix(domain, version, resource, scope, language)
        seen, _ = await self._run("coverage", _PAGES_SEEN, (len(prefix), prefix))
        pages_seen = int(seen[0][0])
        return Coverage(
            domain=domain,
            resource=resource,
            api_version=version,
            language_code=language,
            scope=scope,
            state=_state(pages_seen, pages_total, last_checked),
            total_count=total,
            records_held=await self._records_held(
                domain, resource, version, scope, language
            ),
            pages_seen=pages_seen,
            pages_total=pages_total,
            first_seen=first_seen,
            last_checked=last_checked,
        )

    async def _records_held(
        self, domain: str, resource: str, version: str, scope: str, language: str
    ) -> int | None:
        """How many records of this resource are local, or ``None``.

        Counted from the entity rows, which is the only place the question
        has an exact answer: a card is local whichever page delivered it.
        That makes the figure meaningful for the ``all`` scope and
        meaningless for any narrower one, so a narrower one is not given a
        number it would be read as.
        """
        model = self._projections.get((domain, resource))
        if model is None or scope != "all":
            return None
        # The total of an unpaged query, which is the same count by the
        # same route a local filter answers through.
        _, held = await self.entities(
            model,
            filters={"language_code": language},
            api_version=version,
            limit=0,
        )
        return held

    async def clear(
        self,
        *,
        domain: str | None = None,
        tier: CacheTier | None = None,
        key: str | None = None,
    ) -> int:
        """Remove what one selector names, and return how many rows went.

        No argument empties the cache. Exactly one selector per call. The
        figure returned is records, as it always was: the entity rows the
        records sourced go with them, in the same transaction, and are not
        counted twice.

        ponytail: a record keeps one ``source_key``, the last response that
        wrote it, so a card carried by both a global page and an expansion
        page is dropped when that one page is cleared even though the other
        still holds it. ``reindex()`` restores it. A row with several
        sources would need a table of its own to track them, which is more
        machinery than the case is worth.
        """
        given = [
            name
            for name, value in (("domain", domain), ("tier", tier), ("key", key))
            if value is not None
        ]
        if len(given) > 1:
            raise ValueError(f"clear() takes one selector at a time, not {given}")
        if self._config is None:
            return 0

        sql: str
        parameters: tuple[Any, ...]
        source: str
        if key is not None:
            sql, parameters = "DELETE FROM scrydex_records WHERE key = ?", (key,)
            source = "source_key = ?"
        elif tier is not None:
            sql, parameters = (
                "DELETE FROM scrydex_records WHERE tier = ?",
                (CacheTier(tier).value,),
            )
            source = (
                "source_key IN (SELECT key FROM scrydex_records WHERE tier = ?)"
            )
        elif domain is not None:
            # substr rather than LIKE, so a % or _ in a domain name cannot
            # widen the match and nothing needs escaping.
            prefix = f"{domain}/"
            sql, parameters = (
                "DELETE FROM scrydex_records WHERE substr(key, 1, ?) = ?",
                (len(prefix), prefix),
            )
            source = "substr(source_key, 1, ?) = ?"
        else:
            sql, parameters = "DELETE FROM scrydex_records", ()
            source = ""

        # The derived rows go first, because the tier selector reads the
        # records to find out which keys they came from. Each table is
        # ensured before it is deleted from, so clearing a cache that has
        # never written an entity row is a no-op and not an error.
        statements: list[Statement] = []
        for model in self._projections.values():
            statements += self._ensure(model)
        statements += [
            (f"DELETE FROM {table}{f' WHERE {source}' if source else ''}", parameters)
            for table in self._tables()
        ]
        if domain is None and key is None:
            statements += [("DELETE FROM scrydex_coverage", ())]
        elif domain is not None:
            statements += [
                ("DELETE FROM scrydex_coverage WHERE domain = ?", (domain,))
            ]
        results = await self._batch("clear", [*statements, (sql, parameters)])
        return results[-1][1]

    def _tables(self) -> list[str]:
        """Every entity table the registered projections name."""
        return sorted(
            {
                projection.table
                for model in self._projections.values()
                for projection in projections.reachable(model)
            }
        )

    async def stats(self) -> dict[str, Any]:
        """Records, size on disk, hit rate and the oldest entry.

        The hit and miss counters are this instance's, kept since it was
        constructed and never persisted — they are not a lifetime figure
        for the database.
        """
        total = self._hits + self._misses
        answer: dict[str, Any] = {
            "records": 0,
            "size": 0,
            "hit_rate": self._hits / total if total else 0.0,
            "oldest_entry": None,
        }
        if self._config is None:
            return answer

        rows, _ = await self._run(
            "stats", "SELECT COUNT(*), MIN(fetched_at) FROM scrydex_records"
        )
        answer["records"], answer["oldest_entry"] = rows[0]
        path = self._config.database_path()
        answer["size"] = sum(
            sidecar.stat().st_size
            for sidecar in (path, path.with_name(path.name + "-wal"))
            if sidecar.exists()
        )
        return answer

    async def close(self) -> None:
        """Idempotent. An operation afterwards raises rather than reopening."""
        if self._closed:
            return
        self._closed = True
        if self._connection is not None:
            connection, self._connection = self._connection, None
            await asyncio.to_thread(connection.close)

    async def __aenter__(self) -> CacheManager:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def _run(
        self, operation: str, sql: str, parameters: Parameters = ()
    ) -> tuple[list[Any], int]:
        """One statement, which is what most operations are."""
        return (await self._batch(operation, [(sql, parameters)]))[0]

    async def _batch(
        self, operation: str, statements: Sequence[Statement]
    ) -> list[tuple[list[Any], int]]:
        """Several statements, one transaction. Rows and rowcount per statement.

        A response and everything derived from it land together or not at
        all, which is the whole reason this exists: an entity row that
        committed while its record did not would be a row with no source.

        A list of parameter tuples rather than one tuple is an
        ``executemany``, which is what the hundred entity rows of a page are.
        """
        if self._closed:
            raise CacheError(
                f"cache {operation}: the cache is closed", operation=operation
            )
        async with self._lock:
            return await asyncio.to_thread(self._execute, operation, statements)

    def _execute(
        self, operation: str, statements: Sequence[Statement]
    ) -> list[tuple[list[Any], int]]:
        """The whole of the thread's work: connect if needed, run, commit."""
        assert self._config is not None
        with sqlite.translating(operation):
            if self._connection is None:
                self._connection = sqlite.connect(self._config.database_path())
            connection = self._connection
            results: list[tuple[list[Any], int]] = []
            try:
                for sql, parameters in statements:
                    cursor = (
                        connection.executemany(sql, parameters)
                        if isinstance(parameters, list)
                        else connection.execute(sql, parameters)
                    )
                    results.append((cursor.fetchall(), cursor.rowcount))
            except BaseException:
                connection.rollback()
                raise
            connection.commit()
            return results
