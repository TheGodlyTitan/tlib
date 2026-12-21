"""Covers the GitHub example in both execution modes."""
from __future__ import annotations
from pathlib import Path
import asyncio
import json

import pytest

from endpoint import (
    ForbiddenError,
    RateLimitTracker,
    RateLimitError,
    NotFoundError,
    MemoryCache,
    Result,
)
from endpoint.testing import AsyncMockTransport, MockTransport, Route
from github import AsyncGitHub, CreateIssue, GitHub, Issue


FIXTURES = Path(__file__).parents[1] / "examples" / "github" / "fixtures"
REPO     = "/repos/cli/cli"
STORE    = "https://objects.githubusercontent.com"


def load(name: str):
    """Return one fixture's parsed body."""
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def routes() -> list[Route]:
    """Return an answer for every operation the tests call."""
    issue = load("issues")[0]
    limit = {"x-ratelimit-limit": "60", "x-ratelimit-remaining": "57"}
    return [
        Route.json("GET", REPO, load("repository"), headers=limit),
        Route.json("GET", f"{REPO}/issues", load("issues")),
        Route.json("POST", f"{REPO}/issues", issue, 201),
        Route.json("GET", f"{REPO}/pulls", load("pulls")),
        Route.json("GET", f"{REPO}/releases", load("releases")),
        Route.json("GET", f"{REPO}/releases/latest", load("releases")[0]),
    ]


def bound(transport: MockTransport, token: str | None = None, **settings):
    """Return the blocking client's repository, bound."""
    api = GitHub(token, transport=transport, **settings)
    return api.repositories.bind(owner="cli", repo="cli")


def test_a_bound_repository_reaches_everything_in_it():
    repo = bound(MockTransport(routes()))
    assert repo.retrieve().owner.login == "octocat"
    assert repo.issues.list().value[0].user.login == "octocat"
    assert repo.pulls.list().value[0].head.ref == "feature"
    assert repo.releases.latest().assets[0].size > 0


def test_a_token_is_optional():
    transport = MockTransport(routes())
    bound(transport).retrieve()
    assert "authorization" not in {k.lower() for k in transport.last.headers}
    assert transport.last.headers["X-GitHub-Api-Version"] == "2022-11-28"
    bound(transport, "t0ken").retrieve()
    assert transport.last.headers["Authorization"] == "Bearer t0ken"


def test_both_modes_send_the_same_requests():
    blocking = MockTransport(routes())
    awaited  = AsyncMockTransport(routes())
    repo     = bound(blocking)
    first    = [
        repo.retrieve(),
        repo.issues.list(state="all").value,
        repo.issues.create(CreateIssue(title="t")),
    ]

    async def go():
        async with AsyncGitHub(transport=awaited) as api:
            repo = api.repositories.bind(owner="cli", repo="cli")
            return [
                await repo.retrieve(),
                (await repo.issues.list(state="all")).value,
                await repo.issues.create(CreateIssue(title="t")),
            ]

    assert asyncio.run(go()) == first
    sent = [(c.method, c.path, c.query, c.content) for c in blocking.calls]
    assert sent == [(c.method, c.path, c.query, c.content) for c in awaited.calls]


def linked_pages() -> list[Route]:
    """Return two pages of issues joined by a ``Link`` header."""
    following = (
        "<https://api.github.com/repositories/212613049/issues?page=2>; "
        'rel="next", <https://api.github.com/x?page=2>; rel="last"'
    )
    issues = load("issues")
    return [
        Route.json("GET", f"{REPO}/issues", issues[:1],
                   headers={"link": following}),
        Route.json("GET", "/repositories/212613049/issues", issues[1:]),
    ]


def test_pages_follow_the_link_header():
    transport = MockTransport(linked_pages())
    api       = GitHub("t0ken", transport=transport)
    first     = api.repositories.bind(owner="cli", repo="cli").issues.list()
    pages     = list(api.pages(first, Result[list[Issue]]))
    assert [i.id for p in pages for i in p.value] == [
        i["id"] for i in load("issues")
    ]
    assert transport.last.headers["Authorization"] == "Bearer t0ken"


def test_awaited_pages_follow_the_link_header():
    async def go():
        async with AsyncGitHub(
            transport=AsyncMockTransport(linked_pages()),
        ) as api:
            repo  = api.repositories.bind(owner="cli", repo="cli")
            first = await repo.issues.list()
            pages = api.pages(first, Result[list[Issue]])
            return [page async for page in pages]
    assert len(asyncio.run(go())) == 2


@pytest.mark.parametrize("headers, error", [
    ({"x-ratelimit-remaining": "0"}, RateLimitError),
    ({"x-ratelimit-remaining": "9", "retry-after": "60"}, RateLimitError),
    ({"x-ratelimit-remaining": "9"}, ForbiddenError),
])
def test_a_403_is_read_for_its_meaning(headers, error):
    denied = Route.json("GET", REPO, load("rate_limited"), 403, headers)
    with pytest.raises(error) as caught:
        bound(MockTransport([denied])).retrieve()
    assert type(caught.value) is error


def test_a_missing_repository():
    missing = Route.json("GET", REPO, load("not_found"), 404)
    with pytest.raises(NotFoundError) as caught:
        bound(MockTransport([missing])).retrieve()
    assert caught.value.body["message"] == "Not Found"


def test_the_allowance_is_tracked():
    tracker = RateLimitTracker()
    bound(MockTransport(routes()), on_response=tracker).retrieve()
    assert (tracker.current.remaining, tracker.current.limit) == (57, 60)


def test_an_unchanged_repository_is_not_sent_again():
    transport = MockTransport()
    transport.script(
        Route.json("GET", REPO, load("repository"), headers={"etag": 'W/"1"'}),
        Route("GET", REPO, 304),
    )
    repo = bound(transport, cache=MemoryCache())
    assert repo.retrieve() == repo.retrieve()
    assert transport.last.headers["If-None-Match"] == 'W/"1"'


def test_an_upload_goes_to_its_own_host_with_the_token():
    asset     = load("releases")[0]["assets"][0]
    transport = MockTransport([
        Route.json("POST", f"{REPO}/releases/7/assets", asset, 201),
    ])
    repo = bound(transport, "t0ken")
    repo.releases.uploads.bind(release_id=7).create(
        "a.zip", b"PK", content_type="application/zip",
    )
    call = transport.last
    assert call.url.startswith("https://uploads.github.com/")
    assert call.headers["Authorization"] == "Bearer t0ken"
    sent = {k.lower(): v for k, v in call.headers.items()}
    assert sent["content-type"] == "application/zip"


def test_a_download_leaves_the_token_behind():
    transport = MockTransport([
        Route("GET", f"{REPO}/releases/assets/9", 302,
              headers={"location": f"{STORE}/file?sig=1"}),
        Route("GET", "/file", 200, b"contents",
              {"content-type": "application/octet-stream"}),
    ])
    with bound(transport, "t0ken").releases.download(9) as stream:
        assert b"".join(stream) == b"contents"
    assert transport.last.url.startswith(STORE)
    assert "authorization" not in {k.lower() for k in transport.last.headers}
