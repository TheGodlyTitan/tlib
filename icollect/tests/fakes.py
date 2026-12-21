from __future__ import annotations
from typing import TYPE_CHECKING
from types import SimpleNamespace
import contextlib

from config import DiscordConfig
from api.content.live import publish_catalog
from api.config import APIConfig
from api.core import iCollectAPI

if TYPE_CHECKING:
    from typing import Any, AsyncGenerator
    from database.types import AsyncSession


__all__ = (
    "discord_sections",
    "api_sections",
    "NO_SECTIONS",
    "FakeAPI",
)


def discord_sections(**named) -> SimpleNamespace:
    """
    Stand in for `DiscordConfig`, carrying only the sections named.

    Every other section is None, which is what an index that does not
    name it produces. A suite used to build this namespace itself and
    list only its own feature, so each provider or constructor that
    started reading a second section broke six conftests at once.
    Every extension switch is discovered here too: a fake config with
    no `discord` half at all fails the lookup rather than reporting no
    switch.

    The section names come from `DiscordConfig` itself, so a feature
    added there needs no change here.

    Parameters
    ----------
    **named
        Sections to populate, by their `DiscordConfig` field name.

    Returns
    -------
    `SimpleNamespace`
        One attribute per `DiscordConfig` section.
    """
    return SimpleNamespace(**(dict.fromkeys(DiscordConfig.model_fields) | named))


def api_sections(**named) -> SimpleNamespace:
    """
    Stand in for `APIConfig`, carrying only the sections named.

    The counterpart to `discord_sections`, and it exists for the same
    reason: `iCollectAPI.__init__` reads `api.accounts` for the status
    cache, and a suite that names only its own feature would break the
    moment the constructor started reading a second section.

    Parameters
    ----------
    **named
        Sections to populate, by their `APIConfig` field name.

    Returns
    -------
    `SimpleNamespace`
        One attribute per `APIConfig` section.
    """
    return SimpleNamespace(**(dict.fromkeys(APIConfig.model_fields) | named))


NO_SECTIONS = SimpleNamespace(
    api     = api_sections(),
    discord = discord_sections(),
)
"""A config with nothing configured, for a test that reads none of it."""


# What `FakeAPI` fills in on a config namespace that does not name it.
# Seven conftests build `SimpleNamespace(api=api_sections(...))`
# themselves, so a domain the constructor starts reading would break
# all seven at once; this does for the root what `discord_sections`
# and `api_sections` do for the sections under it.
ROOT_SECTIONS = {
    "api":     api_sections,
    "discord": discord_sections,
}


class FakeAPI(iCollectAPI):
    """
    The real `iCollectAPI`, over a session the test already holds.

    Subclassed rather than constructed, and this is the whole reason:
    the real `get_service` opens a session of its own, and a test
    asserting on rows its fixtures flushed needs the session they were
    flushed in. Overriding that one method leaves every provider above
    it the real one, which is what makes a feature test cover its own
    provider rather than a stand-in for one.

    No commit, deliberately
    -----------------------
    The real `get_service` commits on clean exit and rolls back on a
    raise. Neither happens here, because the test session is never
    committed: a rollback would discard the rows the fixtures flushed
    rather than only the service's own writes. A test that needs the
    commit semantics pins them against a real `iCollectAPI` in
    `tests/api/test_core.py`.

    Replaces twelve bindings
    ------------------------
    Before the providers existed, each suite's `FakeBot` carried its own
    `get_service` and each cog carried its own `_get_service`, so a
    service's construction was written twice per feature and the test
    copy could drift from the real one. There is one of each now.

    Parameters
    ----------
    session : `AsyncSession`
        The session every service is constructed over.
    config : `Any`
        Stands in for `ICollectConfig`. The providers only read
        attributes off it, so a `SimpleNamespace` carrying the sections
        a suite needs is enough. `None` means `NO_SECTIONS`.
    catalog : `Any`
        The catalog the providers hand to the services that take one.
        Published to the one `api/content/live.py` shares, because that
        is where every provider reads it from. The root conftest
        autouse reset is what keeps it out of the next test.
    pools : `Any`
        The pool manager, for the providers that take one.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        config:  Any,
        catalog: Any = None,
        pools:   Any = None,
    ) -> None:
        # Published rather than held: the providers read the shared
        # catalog, and `publish_catalog` is the only way to set it.
        # Only when there is one, because a suite that published its
        # own catalog before building this would otherwise lose it, and
        # an unpublished catalog already reads back as None.
        if catalog is not None:
            publish_catalog(catalog)

        super().__init__(
            config   = _completed(config) if config is not None else NO_SECTIONS,
            database = None,
            pools    = pools,
        )
        self._session = session

    @contextlib.asynccontextmanager
    async def get_service[T](
        self,
        cls: type[T],
        **kwargs,
    ) -> AsyncGenerator[T, None]:
        """Construct `cls` over the test's session, and commit nothing."""
        yield cls(self._session, **kwargs)


def _completed(config: Any) -> Any:
    """
    Fill in the root sections a suite's config namespace omits.

    Parameters
    ----------
    config : `Any`
        The namespace standing in for `ICollectConfig`.

    Returns
    -------
    `Any`
        The same namespace, with every member of `ROOT_SECTIONS`
        present.
    """
    for name, default in ROOT_SECTIONS.items():
        if not hasattr(config, name):
            setattr(config, name, default())
    return config
