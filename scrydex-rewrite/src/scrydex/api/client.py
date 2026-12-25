from __future__ import annotations
from typing import ClassVar, TYPE_CHECKING
import logging

from endpoint import AsyncClient, EndpointError, mount

from scrydex.errors import CreditCapError, LibraryError, LocalOnlyError
from scrydex.utils import utcnow

from .account import AccountAPI
from .auth import ScrydexAuth
from .credit_cap import CreditCap
from .failures import read_message, translate_failure
from .game import GameAPI
from .response import ScrydexResponse
from .retries import ScrydexRetries

if TYPE_CHECKING:
    from endpoint import AsyncTransport, Runtime
    from scrydex.config import ScrydexConfig
    from .request import ApiRequest


__all__ = (
    "ApiClient",
)


LOG = logging.getLogger(__name__)


class ApiClient(AsyncClient):
    """The authenticated session with the Scrydex API.

    Parameters
    ----------
    transport : `AsyncTransport` | `None`
        What sends the requests. `None` uses Endpoint's own.
    offline : `bool`
        Whether to refuse every request. Paths can still be built, and no
        credentials are read.

    Raises
    ------
    `ConfigError`
        If the configuration carries no API key or no team ID.
    """

    HEADERS: ClassVar[dict[str, str]] = {"Accept": "application/json"}

    error_message = staticmethod(read_message)

    def __init__(
        self,
        config: ScrydexConfig,
        *,
        transport: AsyncTransport | None = None,
        offline:   bool = False,
    ) -> None:
        settings     = config.http
        base_url     = str(settings.base_url)
        auth         = None if offline else ScrydexAuth(*config.credentials())
        self.offline = offline
        self._cap    = CreditCap()
        super().__init__(
            host       = base_url.rstrip("/"),
            auth       = auth,
            timeout    = settings.timeout,
            retry      = ScrydexRetries(settings.max_retries),
            transport  = transport,
            on_request = self._cap.check,
        )

    @mount("/{game}/v1")
    def game(self) -> GameAPI: ...

    # GAP-10: a path segment cannot be optional, so the language has a mount.
    @mount("/{game}/v1/{language}")
    def localized(self) -> GameAPI: ...

    @mount()
    def account(self) -> AccountAPI: ...

    # GAP-04: reading a mount of a closed client raises before `send` is
    # reached, so there is no call to translate the error of.
    def require_runtime(self) -> Runtime:
        """Return the runtime, which every mounted resource reads.

        Raises
        ------
        `LibraryError`
            If the client is closed.
        """
        if self.closed:
            raise LibraryError("the client is closed; build a new one")
        return super().require_runtime()

    def require_session(self, asked: str) -> None:
        """Raise if no request can be sent.

        Raises
        ------
        `LocalOnlyError`
            If the client is offline.
        """
        if self.offline:
            raise LocalOnlyError(asked)

    async def send(self, request: ApiRequest) -> ScrydexResponse:
        """Send one request, retries included, and return its answer.

        Raises
        ------
        `LocalOnlyError`
            If the client is offline.
        `CreditCapError`
            If the account has reached its credit cap. Later billed
            requests raise it again without being sent.
        `ConnectionFailedError`
            If no attempt got a response. The API may still have received
            the request.
        `APIError`
            If the API answered with an error, or with something that is
            not a Scrydex answer.
        """
        self.require_session(request.path)
        LOG.debug("GET %s", request.key)
        try:
            response = await request.call()
        except EndpointError as exc:
            failure = translate_failure(request.path, exc)
            if isinstance(failure, CreditCapError):
                self._cap.close(failure)
            raise failure from exc
        LOG.debug("GET %s -> %d", request.key, response.status_code)
        return ScrydexResponse(
            path       = request.path,
            params     = request.params,
            body       = response.content.decode("utf-8", "replace"),
            fetched_at = utcnow(),
        )
