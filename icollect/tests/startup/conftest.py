from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import contextlib

import pytest

from config.loaders import compose_yaml
from config import ICollectConfig
from api.content import (
    CatalogBuildError,
    ContentError,
    SyncReport,
)
from pools import PoolError

if TYPE_CHECKING:
    from typing import (
        AsyncGenerator,
        Callable,
        Any,
    )


SHIPPED = Path(__file__).resolve().parents[2] / "config" / "icollect.yml"
"""The index `startup()` loads, composed rather than hand-written."""


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    # `compose_yaml` reads both out of the environment, because each
    # embeds a secret and neither is ever written to a config file.
    # The URL is set here as much to displace the one in `.env`, which
    # names the live database file, as to satisfy the lookup.
    monkeypatch.setenv("ICOLLECT_DISCORD_TOKEN", "a-token")
    monkeypatch.setenv(
        "ICOLLECT_DATABASE_URL", "sqlite+aiosqlite:///:memory:",
    )


@pytest.fixture
def report() -> FakeReport:
    """The report every helper in the pipeline records into."""
    return FakeReport()


@pytest.fixture
def make_config() -> Callable[..., ICollectConfig]:
    """
    Build a real config off the shipped index, by section override.

    Real rather than a namespace, because the pipeline reads nine
    fields across four sections and a namespace would keep answering
    after one of them was renamed. The shipped index is the source so
    no test here carries a copy of the minimum valid mapping, which
    `tests/config/test_loaders.py` already owns.

    Parameters
    ----------
    **sections
        Values to merge into one section of the composed mapping, by
        its `ICollectConfig` field name. `sync` and `catalog` name the
        two halves of `api.content` instead, because the pipeline's
        own settings sit a level down.

    Returns
    -------
    `ICollectConfig`
        The validated config.
    """
    def make(**sections: dict[str, Any]) -> ICollectConfig:
        raw     = compose_yaml(SHIPPED)
        content = raw["api"]["content"]
        for name, values in sections.items():
            if name in ("sync", "catalog"):
                content[name] = content.get(name, {}) | values
            else:
                raw[name] = raw.get(name, {}) | values
        return ICollectConfig.from_dict(raw)
    return make


# ── The Report ────────────────────────────────────────────────────────────────

class FakeReport:
    """
    Collects what each startup step recorded, in the order recorded.

    Stands in for `StartupReport` because the real class offers no way
    to read a step back: `_steps` is private and `render()` is a
    formatted block. What that block looks like is
    `tests/utils/logging/test_startup.py`'s subject, so these suites
    assert the labels and leave the rendering there.
    """

    def __init__(self) -> None:
        self.steps: list[tuple[str, bool, str]] = []
        self.emitted = 0

    def record(self, label: str, ok: bool, detail: str) -> None:
        """Record one step, as `StartupReport.record` would."""
        self.steps.append((label, ok, detail))

    def emit(self) -> None:
        """Count the emission rather than rendering a block."""
        self.emitted += 1

    @property
    def labels(self) -> list[str]:
        """Every recorded label, in the order recorded."""
        return [label for label, _, _ in self.steps]


# ── The Collaborators ─────────────────────────────────────────────────────────

# Each of these stands in for something another suite owns: the
# database package, the content pipeline and the pool load all have
# their own. What is left to these two modules is the wiring, meaning
# which collaborator is handed what, in which order, and what the
# report says about it, so that is all these carry.

class FakeDatabase:
    """
    Stands in for `Database`, with no engine behind it.

    `calls` is what `_init_database` did to it and `sessions` is how
    many the two helpers after it opened, which is how a sync that was
    left off is told from one that ran.
    """

    def __init__(
        self,
        *,
        url:       str,
        echo:      bool = False,
        pool_size: int  = 5,
    ) -> None:
        self.url       = url
        self.echo      = echo
        self.pool_size = pool_size

        self.calls: list[str] = []
        self.sessions = 0

    async def start(self) -> None:
        self.calls.append("start")

    async def create_all(self) -> None:
        self.calls.append("create_all")

    async def verify_schema(self) -> None:
        self.calls.append("verify_schema")

    @contextlib.asynccontextmanager
    async def get_session(self) -> AsyncGenerator[object, None]:
        """Hand out a session object nothing reads."""
        self.sessions += 1
        yield object()


class FakeCatalog:
    """
    Carries the two collections the pipeline measures.

    Both are read with `len`, so a `range` stands in for the mapping
    the real store holds without building one.
    """

    def __init__(self, cards: int, prints: int) -> None:
        self.cards  = range(cards)
        self.prints = range(prints)


class FakeContentService:
    """
    Stands in for `ContentService`, over a catalog of fixed size.

    Both counts are over a thousand so the detail they produce carries
    the thousands separator the helper formats with.

    Attributes
    ----------
    session : `object`
        The session it was constructed over. Each helper opens its own,
        so this is how a test reads which one a call got.
    config : `Any`
        The section it was constructed with.
    result : `SyncReport`
        What `sync()` hands back. Passed in, since the report is the
        only thing a test can choose about a sync that worked.
    published : `list`
        Every catalog `publish()` was given, which is how a build that
        published is told from one that only returned.
    """

    CARDS  = 1_200
    PRINTS = 3_400

    def __init__(
        self,
        session: object = None,
        *,
        config:  Any = None,
        result:  SyncReport | None = None,
    ) -> None:
        self.session = session
        self.config  = config
        self.result  = result if result is not None else SyncReport()

        self.published: list[FakeCatalog] = []

    @property
    def catalog(self) -> FakeCatalog | None:
        """The last catalog published, or None if there was none."""
        return self.published[-1] if self.published else None

    def publish(self, catalog: FakeCatalog) -> None:
        self.published.append(catalog)

    async def build(self) -> FakeCatalog:
        return FakeCatalog(self.CARDS, self.PRINTS)

    async def sync(self) -> SyncReport:
        return self.result


class FakePoolManager:
    """Stands in for `PoolManager`, built with a fixed pool count."""

    pool_count = 7

    def __init__(self, catalog: object = None, config: Any = None) -> None:
        self.catalog = catalog
        self.config  = config

    @classmethod
    def build(cls, catalog: object, config: Any) -> FakePoolManager:
        return cls(catalog, config)


# ── The Failures ──────────────────────────────────────────────────────────────

# One per step that can refuse to finish. Named for what they do
# rather than for what they stand in for, because failing is the whole
# of what they carry. Each subclasses the double it fails as, so the
# constructor keeps taking what the pipeline hands it.

class ExplodingSyncService(FakeContentService):
    """Fails the sync with the error `_sync_content` catches."""

    async def sync(self) -> SyncReport:
        raise ContentError("content root is not a directory")


class ExplodingCatalogService(FakeContentService):
    """Fails the build with the error `_build_catalog` catches."""

    async def build(self) -> FakeCatalog:
        raise CatalogBuildError("no such table: cards")


class ExplodingPoolManager:
    """Fails the build with the error `_build_pools` catches."""

    @classmethod
    def build(cls, catalog: object, config: Any) -> FakePoolManager:
        raise PoolError("pool 'standard' rates sum to 98.0")
