"""
`ContentService`: what it publishes, and what it hands the builder and
the sync.

The two collaborators are patched as module attributes of
`api.content.service`, which is the seam: the service constructs both
itself, so a test has no other way to read what they were handed. What
each one then does is `tests/api/content/catalog/` and
`tests/api/content/sync/`.

The catalog it publishes to is the one `api/content/live.py` shares, so
these read it back off the service rather than off an object of their
own. The root conftest autouse reset is what keeps a publish here out
of the next test.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

import pytest

from api.content import service as module
from api.content import (
    ContentService,
    CatalogConfig,
    ContentConfig,
    SyncConfig,
    SyncReport,
)

if TYPE_CHECKING:
    from typing import Any


# ── The Doubles ───────────────────────────────────────────────────────────────

# Neither stands in for behaviour another suite owns: each records the
# arguments the service chose, which is all this module asserts.

class FakeCatalog:
    """Stands in for `Catalog`, which the service never reads."""


class FakeCatalogBuilder:
    """Records the settings it was built with, and returns a catalog."""

    def __init__(
        self,
        session: object,
        *,
        warn_above_mb:   float | None,
        measure_size:    bool,
        check_integrity: bool,
        strict:          bool,
    ) -> None:
        self.session  = session
        self.settings = {
            "warn_above_mb":   warn_above_mb,
            "measure_size":    measure_size,
            "check_integrity": check_integrity,
            "strict":          strict,
        }
        built.append(self)

    async def build(self) -> FakeCatalog:
        return FakeCatalog()


class FakeContentSync:
    """Records the session and config it was handed, and reports nothing."""

    def __init__(self, session: object, config: Any) -> None:
        self.session = session
        self.config  = config
        synced.append(self)

    async def sync(self) -> SyncReport:
        return SyncReport()


built:  list[FakeCatalogBuilder] = []
synced: list[FakeContentSync]    = []
"""Every collaborator the service constructed, in order."""


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _recordings() -> None:
    built.clear()
    synced.clear()


@pytest.fixture
def settings() -> dict[str, Any]:
    """
    Catalog settings with every field away from its model default.

    A service that dropped one and let the builder default would pass
    against the defaults.
    """
    return {
        "warn_above_mb":   12.5,
        "measure_size":    False,
        "check_integrity": False,
        "strict":          False,
    }


@pytest.fixture
def config(settings: dict[str, Any]) -> ContentConfig:
    """The whole package's section, both halves populated."""
    return ContentConfig(
        sync    = SyncConfig(source=Path("data/content")),
        catalog = CatalogConfig(**settings),
    )


@pytest.fixture
def session() -> object:
    """The session both methods work through, which neither double reads."""
    return object()


@pytest.fixture
def service(
    session:     object,
    config:      ContentConfig,
    monkeypatch: pytest.MonkeyPatch,
) -> ContentService:
    """A service over both doubles, with nothing published."""
    monkeypatch.setattr(module, "CatalogBuilder", FakeCatalogBuilder)
    monkeypatch.setattr(module, "ContentSync", FakeContentSync)
    return ContentService(session, config=config)


# ── Publishing ────────────────────────────────────────────────────────────────

def test_a_service_starts_with_nothing_published(
    service: ContentService,
) -> None:
    assert service.catalog is None


def test_publishing_makes_a_catalog_the_one_read_back(
    service: ContentService,
) -> None:
    catalog = FakeCatalog()

    service.publish(catalog)

    assert service.catalog is catalog


def test_a_service_held_across_a_publish_reads_the_new_catalog(
    service: ContentService,
) -> None:
    """
    The point of reading the catalog per call.

    A caller that captured the catalog itself would still be serving
    the first one here, which is the staleness the shared catalog
    exists to remove. Asking for it at the point of use is what every
    long-lived reader does instead.
    """
    first = FakeCatalog()
    service.publish(first)

    held   = service
    second = FakeCatalog()
    service.publish(second)

    assert held.catalog is second
    assert held.catalog is not first


# ── Building ──────────────────────────────────────────────────────────────────

async def test_the_builder_is_handed_every_catalog_setting(
    service:  ContentService,
    session:  object,
    settings: dict[str, Any],
) -> None:
    # Four settings, unpacked here and nowhere else now. A dropped one
    # is a boot that measures nothing or skips the integrity pass.
    await service.build()

    assert built[0].settings == settings
    assert built[0].session  is session


async def test_building_publishes_nothing(
    service: ContentService,
) -> None:
    # The half of the pair swap that lets a failed pool build leave the
    # previous catalog serving.
    catalog = await service.build()

    assert catalog is not None
    assert service.catalog is None


# ── Syncing ───────────────────────────────────────────────────────────────────

async def test_the_sync_is_handed_the_sync_half_of_the_config(
    service: ContentService,
    session: object,
    config:  ContentConfig,
) -> None:
    report = await service.sync()

    assert report.committed is False
    assert synced[0].config  is config.sync
    assert synced[0].session is session


async def test_syncing_leaves_the_published_catalog_alone(
    service: ContentService,
) -> None:
    # One action, one effect: the sync writes rows, and the catalog in
    # memory is still the one built from the previous rows.
    catalog = FakeCatalog()
    service.publish(catalog)

    await service.sync()

    assert service.catalog is catalog
