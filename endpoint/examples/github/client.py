# Generated from aio.py by endpoint.twin. Edit that file instead.
"""Holds the GitHub client, bound by owner and repository."""
from __future__ import annotations
from typing import TYPE_CHECKING, Annotated, Any

from endpoint import (
    operation,
    Namespace,
    paginate,
    PydanticAdapter,
    Resource,
    Client,
    Stream,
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
    from collections.abc import Iterator


__all__ = (
    "Repositories",
    "Releases",
    "Uploads",
    "Issues",
    "GitHub",
    "Pulls",
)


class Issues(Resource[Issue]):
    """Issues of one repository, pull requests included."""

    @operation(OpMethod.GET, "/")
    def list(
        self,
        state:    Annotated[str, Query()]              = "open",
        labels:   Annotated[str | None, Query()]       = None,
        per_page: Annotated[int, Query()]              = 30,
    ) -> Result[list[Issue]]: ...

    @operation(OpMethod.GET, "/{number}")
    def retrieve(self, number: int) -> Issue: ...

    @operation(OpMethod.POST, "/", status=201)
    def create(self, body: CreateIssue) -> Issue: ...


class Pulls(Resource[PullRequest]):
    """Pull requests of one repository."""

    @operation(OpMethod.GET, "/")
    def list(
        self,
        state:    Annotated[str, Query()] = "open",
        per_page: Annotated[int, Query()] = 30,
    ) -> Result[list[PullRequest]]: ...

    @operation(OpMethod.GET, "/{number}")
    def retrieve(self, number: int) -> PullRequest: ...


class Uploads(Resource[Asset]):
    """Release files, sent to the host GitHub serves uploads from."""

    HOST = "https://uploads.github.com"

    @operation(OpMethod.POST, "/", status=201)
    def create(
        self,
        name:         Annotated[str, Query()],
        body:         Annotated[bytes, Body(
            media_type = "application/octet-stream",
        )],
        content_type: Annotated[str | None, Header()] = None,
    ) -> Asset: ...


class Releases(Resource[Release]):
    """Releases of one repository, and the files attached to them."""

    @operation(OpMethod.GET, "/")
    def list(
        self, per_page: Annotated[int, Query()] = 30,
    ) -> Result[list[Release]]: ...

    @operation(OpMethod.GET, "/latest")
    def latest(self) -> Release: ...

    @operation(
        OpMethod.GET,
        "/assets/{asset_id}",
        media_type = "application/octet-stream",
    )
    def download(self, asset_id: int) -> Stream:
        """Return one file unread, redirected to where it is stored."""
        ...

    @resource(path="/{release_id}/assets")
    def uploads(self) -> Uploads: ...


class Repositories(Namespace[Repository]):
    """Repositories. Bind an owner and a name to reach what is in one."""

    PATH = "/repos/{owner}/{repo}"

    @operation(OpMethod.GET, "/")
    def retrieve(self) -> Repository: ...

    @resource(path="/issues")
    def issues(self) -> Issues: ...

    @resource(path="/pulls")
    def pulls(self) -> Pulls: ...

    @resource(path="/releases")
    def releases(self) -> Releases: ...


class GitHub(Client):
    """The GitHub REST API.

    Parameters
    ----------
    token
        A personal access token. `None` reads public data only, at a
        much lower rate limit.

    Examples
    --------
    .. code-block:: python

        with GitHub() as api:
            repo = api.repositories.bind(owner="cli", repo="cli")
            first = repo.issues.list()
            for page in api.pages(first, Result[list[Issue]]):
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
    def repositories(self) -> Repositories: ...

    def pages[PageT: Result[Any]](
        self,
        first: PageT,
        shape: type[PageT],
    ) -> Iterator[PageT]:
        """Yield one listing's pages, following its ``Link`` header.

        Parameters
        ----------
        shape
            The listing's own type, such as ``Result[list[Issue]]``.
        """
        pages = paginate(
            first = first,
            token = lambda page: page.response.links.get("next"),
            fetch = lambda url: self.follow(url, shape),
        )
        for page in pages:
            yield page
