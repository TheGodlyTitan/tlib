from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar, Self

from scrydex.config import ScrydexConfig
from scrydex.errors import ConfigError, StorageError

from .games_client import GamesClient

if TYPE_CHECKING:
    from endpoint import AsyncTransport
    from scrydex.account import Feature


__all__ = (
    "LocalScrydex",
)


class LocalScrydex(GamesClient):
    """Reads the database a `Scrydex` client filled, and nothing else.

    It has the same namespaces and calls. No credential is read, nothing is
    sent, and what is held counts as all there is. A record not held raises
    `NotFoundError`, and anything only the API could do raises
    `LocalOnlyError`. A card asked for with prices or population reports
    counts as held only while an event has not marked those stale.

    Parameters
    ----------
    config : `ScrydexConfig` | `None`
        The settings. `None` reads them from the environment and the
        defaults. Credentials are not required.
    transport : `AsyncTransport` | `None`
        As `Scrydex` takes it. Only the images are sent through it.

    Raises
    ------
    `ConfigError`
        If storage is disabled.
    `StorageError`
        If there is no database file.

    Examples
    --------
    .. code-block:: python

        async with LocalScrydex() as client:
            card = await client.pokemon.get_card("base1-4")
    """

    LOCAL: ClassVar[bool] = True

    def __init__(
        self,
        config: ScrydexConfig | None = None,
        *,
        transport: AsyncTransport | None = None,
    ) -> None:
        config = config or ScrydexConfig()
        if not config.storage.enabled:
            raise ConfigError(
                "storage.enabled is false: a local client serves what a "
                "Scrydex client has already stored, so it cannot run "
                "without a database",
            )
        db_path = config.storage.resolve_db_path()
        # SQLite would make the file, and every lookup would then miss.
        if not db_path.is_file():
            raise StorageError(
                f"no database at {db_path}: a local client serves what a "
                f"Scrydex client has already stored, and there is nothing "
                f"stored here",
            )
        super().__init__(config, transport=transport)

    async def require(self, *features: Feature) -> None:
        """Pass: a plan limits the API, which serves nothing here."""

    async def __aenter__(self) -> Self:
        """Return the client, there being no credentials to prove."""
        self._runtime.api.require_runtime()
        return self
