# Generated from aio.py by endpoint.twin. Edit that file instead.
"""Holds the GitHub client, bound by owner and repository."""
from __future__ import annotations
from collections.abc import Sequence
from typing import TYPE_CHECKING, Annotated, Any

from endpoint import (
    Namespace,
    PydanticAdapter,
    Resource,
    QueryStyle,
    Client,
    Stream,
    BearerAuth,
    namespace,
    operation,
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
    IssueState,
    Repository,
    Release,
    Asset,
    Issue,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Unpack

    from endpoint import ClientOptions


__all__ = (
    "Repositories",
    "Releases",
    "Uploads",
    "Issues",
    "GitHub",
    "Pulls",
)


Labels = Annotated[Sequence[str] | None, Query(style=QueryStyle.COMMA)]
"""Label names, sent as one comma-separated value."""


def next_link(page: Result[Any], sent: Mapping[str, Any]) -> str | None:
    """Return the next page's URL from the ``Link`` header, or `None`."""
    return page.response.links.get("next")


class Issues(Resource[Issue]):
    """Issues of one repository, pull requests included."""

    @operation.get("/", next_page=next_link)
    def list(
        self,
        state:    Annotated[IssueState, Query()] = "open",
        labels:   Labels                         = None,
        per_page: Annotated[int, Query()]        = 30,
    ) -> Result[list[Issue]]:
        """List issues, those carrying every one of `labels`."""
        ...

    @operation.get("/{number}")
    def retrieve(self, number: int) -> Issue: ...

    @operation.post("/", status=201)
    def create(self, body: CreateIssue) -> Issue: ...


class Pulls(Resource[PullRequest]):
    """Pull requests of one repository."""

    @operation.get("/", next_page=next_link)
    def list(
        self,
        state:    Annotated[IssueState, Query()] = "open",
        per_page: Annotated[int, Query()]        = 30,
    ) -> Result[list[PullRequest]]: ...

    @operation.get("/{number}")
    def retrieve(self, number: int) -> PullRequest: ...


class Uploads(Resource[Asset]):
    """Release files, sent to the host GitHub serves uploads from."""

    HOST = "https://uploads.github.com"

    @operation.post("/", status=201)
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

    @operation.get("/", next_page=next_link)
    def list(
        self, per_page: Annotated[int, Query()] = 30,
    ) -> Result[list[Release]]: ...

    @operation.get("/latest")
    def latest(self) -> Release: ...

    @operation.get(
        
        "/assets/{asset_id}",
        headers = {"Accept": "application/octet-stream"},
    )
    def download(self, asset_id: int) -> Stream:
        """Return one file unread, redirected to where it is stored."""
        ...

    @resource(path="/{release_id}/assets")
    def uploads(self) -> Uploads: ...


class Repositories(Namespace[Repository]):
    """Repositories. Bind an owner and a name to reach what is in one."""

    PATH = "/repos/{owner}/{repo}"

    @operation.get("/")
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
            for page in repo.issues.list.pages(state="all"):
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

    def __init__(
        self, token: str | None = None, **options: Unpack[ClientOptions],
    ) -> None:
        auth = BearerAuth(token) if token else None
        super().__init__(auth=auth, **options)

    @staticmethod
    def error_message(body: Any) -> str | None:
        """Return the message the API puts on an error body."""
        message: str = body["message"]
        return message

    @namespace()
    def repositories(self) -> Repositories: ...
