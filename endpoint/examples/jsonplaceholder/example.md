# JSONPlaceholder — Example specification

A public practice REST API. Writes are accepted and not kept.

| | |
|---|---|
| Host | `https://jsonplaceholder.typicode.com` |
| Authentication | none |

## Structure

```text
JSONPlaceholder
├── posts       list, retrieve, comments, create, replace, update, delete
├── comments, albums, photos, todos, users   (shared Collection base)
```

## Contracts

- `posts` answers in dataclasses and maps `userId` to `user_id`.
- The other collections answer in dictionaries.
- A field left `None` in `UpdatePost` is not sent.

## Usage

```python
with JSONPlaceholder() as api:
    api.posts.list(user_id=1)
    api.posts.create(CreatePost("Title", "Body", user_id=1))
    api.request("GET", "/posts", list[Post], params={"_limit": 1})
```

## Concepts explored

The smallest complete client: CRUD, nested reads, filters, inherited
operations and undeclared calls.

## Tests

`tests/test_jsonplaceholder.py`; `python -m jsonplaceholder` for a live run.
