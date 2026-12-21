"""The client that answers from the local database alone."""
from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.core import BaseClient

from scrydex.riftbound import RiftboundNamespace
from scrydex.one_piece import OnePieceNamespace
from scrydex.lorcana import LorcanaNamespace
from scrydex.pokemon import PokemonNamespace
from scrydex.gundam import GundamNamespace
from scrydex.mtg import MTGNamespace

from scrydex.config import ScrydexConfig
from scrydex.errors import StorageError, ConfigError
from scrydex.storage import ScrydexStorage

if TYPE_CHECKING:
    from typing import Self
    from scrydex.account import Feature


__all__ = (
    "LocalScrydex",
)


class LocalScrydex(BaseClient):
    """Client for reading Scrydex data from the local database only.

    Has the same namespaces and calls as `Scrydex`, answered from the same
    tables: no session, no credential read, and no request that could
    cost a credit. The database is filled by `Scrydex` beforehand, and
    this client never adds to it.

    Parameters
    ----------
    config : `ScrydexConfig` | `None`
        Client settings, the same model `Scrydex` takes. The credentials
        in it are not read and not required; the database is. `None`
        reads the database from the default location.

    Raises
    ------
    `StorageError`
        If the database does not exist, cannot be opened, or was written
        by a newer release of the SDK.

    Notes
    -----
    A lookup the database cannot answer raises instead of asking the
    API: `NotFoundError` for a record it does not hold, and
    `LocalOnlyError` for anything only the API could provide.
    A search returns only what is stored, however little that is.
    The syncs, the TTL refresh and the webhooks are on `Scrydex` only.

    Examples
    --------
    ```
    async with LocalScrydex() as client:
        card = await client.pokemon.get_card("base1-4")
    ```
    """

    def __init__(self, config: ScrydexConfig | None = None) -> None:
        super().__init__(config)

        # The same six lines as `Scrydex.__init__`, written again rather
        # than shared, because a local client refuses calls a `Scrydex`
        # answers. Explicit also keeps the namespaces typed, which a
        # loop over a mapping would not.
        #
        # NOTE: a seventh namespace has to be added in both places.
        self.pokemon   = PokemonNamespace(self)
        self.lorcana   = LorcanaNamespace(self)
        self.riftbound = RiftboundNamespace(self)
        self.gundam    = GundamNamespace(self)
        self.one_piece = OnePieceNamespace(self)
        self.mtg       = MTGNamespace(self)

    # The three steps this client answers differently. Everything else
    # `BaseClient.__init__` does, it does for this client too, so an
    # attribute added there is an attribute this client has.

    def _default_config(self) -> ScrydexConfig:
        """Return the configuration a client built without one runs on."""
        return ScrydexConfig()

    def _open_session(self) -> None:
        """Return `None`: this client opens nothing and buys nothing.

        The one hook that would have demanded the credentials, which is
        why a configuration carrying none still serves this client.

        Returns
        -------
        `None`
            How every layer below tells this client from one that can
            pay for a storage miss.
        """
        return None

    def _open_storage(self) -> ScrydexStorage:
        """Return the database, opened read-mostly and uncapped.

        No `max_response_bytes`: the cap deletes bodies on the
        understanding that a later sweep can buy them back, and this
        client cannot buy anything. `StorageManager.prune` is still
        reachable through `storage`.

        Returns
        -------
        `ScrydexStorage`
            The storage layer, opened on the configured path.

        Raises
        ------
        `ConfigError`
            If storage is turned off. This client reads the database and
            nothing else, so it has nothing to serve from.
        `StorageError`
            If the configuration names a database that is not there.
            This is the half of the configuration this client requires,
            as `ScrydexConfig.credentials` is the half a client that
            reaches the API requires.
        """
        if not self.config.storage.enabled:
            raise ConfigError(
                "storage.enabled is false: a local client serves what a "
                "Scrydex client has already stored, so it cannot run "
                "without a database",
            )
        db_path = self.config.storage.resolve_db_path()
        # SQLite would make the file and answer every lookup with a
        # miss, which reads as data loss rather than a path typed wrong.
        if not db_path.is_file():
            raise StorageError(
                f"no database at {db_path}: a local client serves what a "
                f"Scrydex client has already stored, and there is nothing "
                f"stored here",
            )
        return ScrydexStorage(db_path, local=True)

    # `account` and `_read_plan` are not overridden: both already refuse
    # a client with no session, `AccountNamespace.get_usage` being where
    # the one request either of them makes is sent. `require` is the
    # exception.

    async def require(self, *features: Feature) -> None:
        """Pass, whatever is asked for.

        A plan says what the API will serve, and nothing here is served
        by the API. What a stored card carries already decides a read.

        Parameters
        ----------
        *features : `Feature`
            Ignored.
        """

    async def __aenter__(self) -> Self:
        """Hand the client over, there being no credentials to prove."""
        # The database is opened on its first query.
        return self
