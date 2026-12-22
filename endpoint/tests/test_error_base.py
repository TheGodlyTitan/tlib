"""Covers one base error that every status failure also belongs to."""
import asyncio

import pytest

from endpoint import (
    AsyncClient,
    AsyncNamespace,
    AuthenticationError,
    Client,
    ConflictError,
    HTTPStatusError,
    InternalServerError,
    Namespace,
    namespace,
    NotFoundError,
    operation,
    RateLimitError,
)
from endpoint.testing import AsyncMockTransport, MockTransport, Route


class ApiError(HTTPStatusError):
    @property
    def code(self) -> str:
        return self.body["code"]


class Gone(ApiError, NotFoundError):
    """Already one of the API's own."""


class Clash(ConflictError):
    """A class of the SDK's that does not extend the base."""


def classify(response):
    body = response.json()
    return {"key": AuthenticationError, "busy": RateLimitError}.get(body["code"])


class Things(Namespace[dict]):
    PATH = "/things"

    @operation("GET", "/")
    def read(self) -> dict: ...

    @operation("GET", "/", errors={404: Gone})
    def own(self) -> dict: ...


class Api(Client):
    HOST       = "https://api.test"
    ERROR_BASE = ApiError
    ERRORS     = {403: classify, 409: Clash}

    @namespace()
    def things(self) -> Things: ...


class AsyncThings(AsyncNamespace[dict]):
    PATH = "/things"

    @operation("GET", "/")
    async def read(self) -> dict: ...


class AsyncApi(AsyncClient):
    HOST       = "https://api.test"
    ERROR_BASE = ApiError

    @namespace()
    def things(self) -> AsyncThings: ...


def fail(call, status, code="c", kind=Api):
    routes = [Route.json("GET", "/things", {"code": code}, status)]
    with pytest.raises(HTTPStatusError) as caught:
        call(kind(transport=MockTransport(routes)))
    return caught.value


@pytest.mark.parametrize("status, code, framework", [
    (404, "c", NotFoundError),
    (429, "c", RateLimitError),
    (409, "c", Clash),
    (403, "key", AuthenticationError),
    (403, "busy", RateLimitError),
    (500, "c", InternalServerError),
    (599, "c", InternalServerError),
])
def test_a_failure_is_the_apis_error_and_its_statuss(status, code, framework):
    error = fail(lambda api: api.things.read(), status, code)
    assert isinstance(error, ApiError)
    assert isinstance(error, framework)
    assert error.code        == code
    assert error.status_code == status


def test_a_status_no_class_covers_is_the_base_itself():
    assert type(fail(lambda api: api.things.read(), 418)) is ApiError


def test_an_entry_already_under_the_base_is_raised_as_written():
    assert type(fail(lambda api: api.things.own(), 404)) is Gone


def test_an_undeclared_call_is_covered():
    error = fail(lambda api: api.request("GET", "/things", dict), 404)
    assert isinstance(error, ApiError) and isinstance(error, NotFoundError)


def test_the_combined_class_is_built_once_and_says_what_it_is():
    first, second = (
        type(fail(lambda api: api.things.read(), 404)) for _ in range(2)
    )
    assert first is second
    assert first.__name__   == "ApiError[NotFoundError]"
    assert first.__module__ == ApiError.__module__


def test_a_client_naming_no_base_is_unchanged():
    class Bare(Api):
        ERROR_BASE = None

    error = fail(lambda api: api.things.read(), 404, kind=Bare)
    assert type(error) is NotFoundError


def test_an_awaited_call_is_covered():
    api = AsyncApi(transport=AsyncMockTransport([
        Route.json("GET", "/things", {"code": "c"}, 503),
    ]))
    with pytest.raises(ApiError) as caught:
        asyncio.run(api.things.read())
    assert isinstance(caught.value, InternalServerError)
