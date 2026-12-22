"""Exercise real request construction against deterministic responses."""


import pytest

from endpoint import NotFoundError
from endpoint.testing import MockTransport, Route
from jsonplaceholder import (
    JSONPlaceholder,
    CreateComment,
    CreatePost,
    UpdatePost,
    Comment,
    Post,
)


POST  = {"userId": 1, "id": 1, "title": "title", "body": "body"}
BUILT = Post(id=1, title="title", body="body", user_id=1)


def test_posts_crud_and_nested_routes():
    comment   = {"postId": 1, "id": 2, "name": "n", "email": "e", "body": "b"}
    transport = MockTransport([
        Route.json("GET", "/posts", [POST]),
        Route.json("GET", "/posts/1", POST),
        Route.json("GET", "/posts/1/comments", [comment]),
        Route.json("POST", "/posts", {**POST, "id": 101}, 201),
        Route.json("PUT", "/posts/1", POST),
        Route.json("PATCH", "/posts/1", POST),
        Route.json("DELETE", "/posts/1", {}),
    ])
    api = JSONPlaceholder(transport=transport)
    new = CreatePost(title="title", body="body", user_id=1)

    assert api.posts.list(user_id=1) == [BUILT]
    assert ("userId", "1") in transport.last.query
    assert api.posts.retrieve(1) == BUILT
    assert api.posts.comments(1)[0].post_id == 1
    assert api.posts.create(new).id == 101
    assert transport.last.json() == {
        "title": "title", "body": "body", "userId": 1,
    }
    assert api.posts.replace(1, new) == BUILT
    assert api.posts.update(1, UpdatePost(title="title")) == BUILT
    assert transport.last.json() == {"title": "title"}
    assert api.posts.delete(1) is None


def test_an_undeclared_route_is_reachable_imperatively():
    transport = MockTransport([Route.json("GET", "/posts", [POST])])
    with JSONPlaceholder(transport=transport) as api:
        found = api.request("GET", "/posts", list[Post], params={"_limit": 1})
    assert found == [BUILT]
    assert transport.last.query == (("_limit", "1"),)


def test_missing_post_raises_native_exception():
    api = JSONPlaceholder(transport=MockTransport([
        Route.json("GET", "/posts/999", {}, 404),
    ]))
    with pytest.raises(NotFoundError):
        api.posts.retrieve(999)


@pytest.mark.parametrize("resource", ["albums", "photos", "todos", "users"])
def test_collection_crud(resource):
    path = f"/{resource}"
    body = {"name": "example"}
    transport = MockTransport([
        Route.json("GET", path, [body]),
        Route.json("GET", f"{path}/1", body),
        Route.json("POST", path, {**body, "id": 101}, 201),
        Route.json("PUT", f"{path}/1", body),
        Route.json("PATCH", f"{path}/1", body),
        Route.json("DELETE", f"{path}/1", {}),
    ])
    with JSONPlaceholder(transport=transport) as api:
        collection = getattr(api, resource)
        assert collection.list() == [body]
        assert collection.retrieve(1) == body
        assert collection.create(body)["id"] == 101
        assert transport.last.json() == body
        assert collection.replace(1, body) == body
        assert transport.last.method == "PUT"
        assert transport.last.json() == body
        assert collection.update(1, body) == body
        assert transport.last.method == "PATCH"
        assert transport.last.json() == body
        assert collection.delete(1) is None


def test_comments_answer_in_one_model():
    sent  = {"name": "n", "email": "e", "body": "b", "postId": 1}
    found = {**sent, "id": 2}
    built = Comment(id=2, name="n", email="e", body="b", post_id=1)
    new   = CreateComment(name="n", email="e", body="b", post_id=1)
    transport = MockTransport([
        Route.json("GET", "/comments", [found]),
        Route.json("GET", "/comments/2", found),
        Route.json("POST", "/comments", found, 201),
        Route.json("PUT", "/comments/2", found),
        Route.json("PATCH", "/comments/2", found),
        Route.json("DELETE", "/comments/2", {}),
    ])
    comments = JSONPlaceholder(transport=transport).comments
    assert comments.list() == [built]
    assert comments.retrieve(2) == built
    assert comments.create(new) == built
    assert transport.last.json() == sent
    assert comments.replace(2, new) == built
    assert transport.last.json() == sent
    assert comments.update(2, {"name": "n"}) == built
    assert transport.last.json() == {"name": "n"}
    assert comments.delete(2) is None


def test_one_post_has_one_shape_by_either_route():
    transport = MockTransport([
        Route.json("GET", "/users/1/posts", [POST]),
        Route.json("GET", "/posts", [POST]),
    ])
    api = JSONPlaceholder(transport=transport)
    assert api.users.posts(1) == api.posts.list(user_id=1) == [BUILT]


@pytest.mark.parametrize(
    ("resource", "kwargs", "expected"),
    [
        ("comments", {"post_id": 3}, [("postId", "3")]),
        ("albums", {"user_id": 3}, [("userId", "3")]),
        ("photos", {"album_id": 3}, [("albumId", "3")]),
        ("todos", {"user_id": 3, "completed": False},
         [("userId", "3"), ("completed", "false")]),
    ],
)
def test_collection_filters(resource, kwargs, expected):
    transport = MockTransport([Route.json("GET", f"/{resource}", [])])
    with JSONPlaceholder(transport=transport) as api:
        assert getattr(api, resource).list(**kwargs) == []
        assert list(transport.last.query) == expected


@pytest.mark.parametrize(
    ("resource", "method", "path"),
    [
        ("albums", "photos", "/albums/1/photos"),
        ("users", "albums", "/users/1/albums"),
        ("users", "todos", "/users/1/todos"),
    ],
)
def test_nested_routes(resource, method, path):
    transport = MockTransport([Route.json("GET", path, [{"id": 1}])])
    with JSONPlaceholder(transport=transport) as api:
        assert getattr(getattr(api, resource), method)(1) == [{"id": 1}]

