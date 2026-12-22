# JSONPlaceholder

A blocking client for [JSONPlaceholder](https://jsonplaceholder.typicode.com/),
a public practice REST API. Writes are accepted and answered, but not kept.

## Setup

From the workspace root:

```bash
pip install -e ./endpoint
PYTHONPATH=endpoint/examples python -m jsonplaceholder
```

The second line runs a short live demonstration. No credentials are needed.

## Usage

```python
from jsonplaceholder import CreatePost, JSONPlaceholder, UpdatePost

with JSONPlaceholder() as api:
    post    = api.posts.retrieve(1)                       # Post
    created = api.posts.create(CreatePost("Example", "Hello", user_id=1))
    api.posts.update(1, UpdatePost(title="Only the title is sent"))
    todos   = api.todos.list(user_id=1, completed=False)  # dictionaries
```

## Operations

`posts`, `comments`, `albums`, `photos`, `todos` and `users` all provide:

| Call | Does |
|---|---|
| `list(...)` | Returns every record matching the filters |
| `retrieve(item_id)` | Returns one record |
| `create(body)` | Adds a record |
| `replace(item_id, body)` | Sends the whole record, with `PUT` |
| `update(item_id, body)` | Sends only what changes, with `PATCH` |
| `delete(item_id)` | Returns nothing |

| Collection | Records | `list` filters | Also |
|---|---|---|---|
| `posts` | `Post` | `user_id` | `comments(post_id)` |
| `comments` | `Comment` | `post_id` | |
| `albums` | dictionary | `user_id` | `photos(album_id)` |
| `photos` | dictionary | `album_id` | |
| `todos` | dictionary | `user_id`, `completed` | |
| `users` | dictionary | none | `posts(user_id)`, `albums(user_id)`, `todos(user_id)` |

`request` reaches an endpoint the client does not declare:

```python
from jsonplaceholder import Post

first = api.request("GET", "/posts", list[Post], params={"_limit": 1})
```

## Behaviour

- **Names.** `Post` and `Comment` use `user_id` and `post_id`. The dictionaries
  keep the API's own names, such as `userId`.
- **Clearing a field.** A field left `None` in `UpdatePost` is not sent, so
  `update` cannot clear one.
- **Errors.** A failure raises Endpoint's exception for its status, such as
  `NotFoundError`.

## Tests

```bash
pytest examples/jsonplaceholder/tests     # from endpoint/, no network
```
