"""Holds the GitHub client, bound by owner and repository."""
from __future__ import annotations
from typing import TYPE_CHECKING, Annotated, Any

from endpoint import (
    async_operation,
    AsyncNamespace,
    paginate_async,
    PydanticAdapter,
    AsyncResource,
    AsyncClient,
    AsyncStream,
    BearerAuth,
    namespace,
    OpMethod,
    resource,
    Header,
    Result,
    Query,
    Body,
)

from .errors import classify_forbidden
from .models import (
    CreateIssue,
    PullRequest,
    Repository,
    Release,
    Asset,
    Issue,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator


__all__ = (
    "AsyncRepositories",
    "AsyncReleases",
    "AsyncUploads",
    "AsyncIssues",
    "AsyncGitHub",
    "AsyncPulls",
)


class AsyncIssues(AsyncResource[Issue]):
    """Issues of one repository, pull requests included."""

    @async_operation(OpMethod.GET, "/")
    async def list(
        self,
        state:    Annotated[str, Query()]              = "open",
        labels:   Annotated[str | None, Query()]       = None,
        per_page: Annotated[int, Query()]              = 30,
    ) -> Result[list[Issue]]: ...

    @async_operation(OpMethod.GET, "/{number}")
    async def retrieve(self, number: int) -> Issue: ...

    @async_operation(OpMethod.POST, "/", status=201)
    async def create(self, body: CreateIssue) -> Issue: ...


class AsyncPulls(AsyncResource[PullRequest]):
    """Pull requests of one repository."""

    @async_operation(OpMethod.GET, "/")
    async def list(
        self,
        state:    Annotated[str, Query()] = "open",
        per_page: Annotated[int, Query()] = 30,
    ) -> Result[list[PullRequest]]: ...

    @async_operation(OpMethod.GET, "/{number}")
    async def retrieve(self, number: int) -> PullRequest: ...


class AsyncUploads(AsyncResource[Asset]):
    """Release files, sent to the host GitHub serves uploads from."""

    HOST = "https://uploads.github.com"

    @async_operation(OpMethod.POST, "/", status=201)
    async def create(
        self,
        name:         Annotated[str, Query()],
        body:         Annotated[bytes, Body(
            media_type = "application/octet-stream",
        )],
        content_type: Annotated[str | None, Header()] = None,
    ) -> Asset: ...


class AsyncReleases(AsyncResource[Release]):
    """Releases of one repository, and the files attached to them."""

    @async_operation(OpMethod.GET, "/")
    async def list(
        self, per_page: Annotated[int, Query()] = 30,
    ) -> Result[list[Release]]: ...

    @async_operation(OpMethod.GET, "/latest")
    async def latest(self) -> Release: ...

    @async_operation(
        OpMethod.GET,
        "/assets/{asset_id}",
        media_type = "application/octet-stream",
    )
    async def download(self, asset_id: int) -> AsyncStream:
        """Return one file unread, redirected to where it is stored."""
        ...

    @resource(path="/{release_id}/assets")
    def uploads(self) -> AsyncUploads: ...


class AsyncRepositories(AsyncNamespace[Repository]):
    """Repositories. Bind an owner and a name to reach what is in one."""

    PATH = "/repos/{owner}/{repo}"

    @async_operation(OpMethod.GET, "/")
    async def retrieve(self) -> Repository: ...

    @resource(path="/issues")
    def issues(self) -> AsyncIssues: ...

    @resource(path="/pulls")
    def pulls(self) -> AsyncPulls: ...

    @resource(path="/releases")
    def releases(self) -> AsyncReleases: ...


class AsyncGitHub(AsyncClient):
    """The GitHub REST API.

    Parameters
    ----------
    token
        A personal access token. `None` reads public data only, at a
        much lower rate limit.

    Examples
    --------
    .. code-block:: python

        async with AsyncGitHub() as api:
            repo = api.repositories.bind(owner="cli", repo="cli")
            first = await repo.issues.list()
            async for page in api.pages(first, Result[list[Issue]]):
                print(len(page.value))
    """

    HOST          = "https://api.github.com"
    ADAPTER       = PydanticAdapter
    MAX_REDIRECTS = 3
    ERRORS        = {403: classify_forbidden}
    HEADERS       = {
        "Accept":               "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent":           "endpoint-example/0.1",
    }

    def __init__(self, token: str | None = None, **settings: Any) -> None:
        auth = BearerAuth(token) if token else None
        super().__init__(auth=auth, **settings)

    @namespace()
    def repositories(self) -> AsyncRepositories: ...

    async def pages[PageT: Result[Any]](
        self,
        first: PageT,
        shape: type[PageT],
    ) -> AsyncIterator[PageT]:
        """Yield one listing's pages, following its ``Link`` header.

        Parameters
        ----------
        shape
            The listing's own type, such as ``Result[list[Issue]]``.
        """
        pages = paginate_async(
            first = first,
            token = lambda page: page.response.links.get("next"),
            fetch = lambda url: self.follow(url, shape),
        )
        async for page in pages:
            yield page
