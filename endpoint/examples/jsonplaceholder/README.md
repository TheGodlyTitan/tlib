# JSONPlaceholder

A blocking client for [JSONPlaceholder](https://jsonplaceholder.typicode.com/),
which needs no API key. Writes are simulated by the service and do not persist.

```python
from jsonplaceholder import JSONPlaceholder

with JSONPlaceholder() as api:
    post = api.posts.retrieve(1)
    comments = api.posts.comments(1)
    photos = api.albums.photos(1)
    todos = api.todos.list(user_id=1, completed=False)
    albums = api.users.albums(1)
    created = api.posts.create({"title": "Example", "body": "Hello", "userId": 1})
```

The `posts`, `comments`, `albums`, `photos`, `todos`, and `users`
namespaces each provide `list`, `retrieve`, `create`, `update`, `patch`,
and `delete`. Relationship filters are available on posts, comments,
albums, photos, and todos; todos can also be filtered by completion.
Nested reads are available through `posts.comments`, `albums.photos`,
and `users.posts`, `users.albums`, and `users.todos`.

To run a short live demonstration from `endpoint/` in PowerShell:

```powershell
$env:PYTHONPATH = "src;examples"
python -m jsonplaceholder
```

Run its deterministic tests with `pytest tests/test_jsonplaceholder.py` from
`endpoint/`. Responses are decoded into dictionaries and lists by the default
adapter.
