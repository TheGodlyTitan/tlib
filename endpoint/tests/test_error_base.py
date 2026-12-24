"""Covers one base error that every status failure also belongs to."""
import asyncio
import copy
import pickle

import pytest

from endpoint import (
    AsyncClient,
    AsyncResource,
    AuthenticationError,
    Client,
    ConflictError,
    HTTPStatusError,
    InternalServerError,
    Resource,
    mount,
    NotFoundError,
    operation,
    RateLimitError,
    Response,
)
from endpoint import errors
from endpoint.testing import AsyncMockTransport, MockTransport, Route

from library import serve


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


class Things(Resource[dict]):
    PATH = "/things"

    @operation("GET", "/")
    def read(self) -> dict: ...

    @operation("GET", "/", errors={404: Gone})
    def own(self) -> dict: ...


class Api(Client):
    HOST       = "https://api.test"
    ERROR_BASE = ApiError
    ERRORS     = {403: classify, 409: Clash}

    @mount()
    def things(self) -> Things: ...


class AsyncThings(AsyncResource[dict]):
    PATH = "/things"

    @operation("GET", "/")
    async def read(self) -> dict: ...


class AsyncApi(AsyncClient):
    HOST       = "https://api.test"
    ERROR_BASE = ApiError

    @mount()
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


def test_the_base_wins_over_the_class_for_the_status():
    class Late(HTTPStatusError):
        retry_after = 5.0

    class Slow(Api):
        ERROR_BASE = Late

    error = fail(lambda api: api.things.read(), 429, kind=Slow)
    assert isinstance(error, RateLimitError)
    assert error.retry_after == 5.0


def test_two_clients_do_not_share_a_combined_class():
    class OtherError(HTTPStatusError):
        """Another API's own error."""

    class Other(Api):
        ERROR_BASE = OtherError

    first  = fail(lambda api: api.things.read(), 404)
    second = fail(lambda api: api.things.read(), 404, kind=Other)
    assert isinstance(second, OtherError)
    assert not isinstance(second, ApiError)
    assert not isinstance(first, OtherError)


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


class Told(HTTPStatusError):
    """An error whose own `__init__` takes other arguments."""

    def __init__(self, code: int, response: Response) -> None:
        super().__init__(f"code {code}", response)
        self.code = code


STATUS_ERRORS = [
    kind for kind in vars(errors).values()
    if isinstance(kind, type) and issubclass(kind, HTTPStatusError)
]


@pytest.mark.parametrize("again", [
    copy.copy, copy.deepcopy, lambda error: pickle.loads(pickle.dumps(error)),
], ids=["copy", "deepcopy", "pickle"])
def test_a_status_error_survives_being_copied(again):
    response = Response(404, {}, b'{"code": "x"}', raw=lambda: None)
    raised   = [kind("gone", response) for kind in STATUS_ERRORS]
    raised.append(Told(7, response))
    for error in raised:
        made = again(error)
        assert (type(made), str(made)) == (type(error), str(error))
        assert (made.status_code, made.body) == (404, {"code": "x"})
    assert made.code == 7


def test_a_combined_error_and_its_explanation_survive_pickling():
    class Explaining(Api):
        error_message = staticmethod(lambda body: body["code"])

    api = Explaining(transport=MockTransport([
        Route.json("GET", "/things", {"code": "lost"}, 404),
    ]))
    with pytest.raises(NotFoundError) as caught:
        api.things.read()
    made = pickle.loads(pickle.dumps(caught.value))
    assert type(made) is type(caught.value)
    assert isinstance(made, ApiError) and isinstance(made, NotFoundError)
    assert (made.code, made.detail) == ("lost", "lost")
    assert str(made) == str(caught.value)


def test_an_error_leaves_an_uploaded_file_behind(tmp_path):
    path = tmp_path / "scan"
    path.write_bytes(b"x")
    with path.open("rb") as file, pytest.raises(NotFoundError) as caught:
        serve(Things, status=404).request(
            "POST", "/x", dict, body={"scan": file},
            media_type="multipart/form-data",
        )
    made = pickle.loads(pickle.dumps(caught.value))
    assert caught.value.response.request.files is not None
    assert made.response.request.files is None


def test_an_unexpected_success_says_what_was_expected():
    class Making(Resource[dict]):
        @operation.post("/", status=201)
        def make(self) -> dict: ...

    with pytest.raises(HTTPStatusError, match="returned 200, expected 201$"):
        serve(Making).c.make()
    with pytest.raises(HTTPStatusError, match="returned 404$"):
        serve(Making, status=404, body=b"").c.make()
