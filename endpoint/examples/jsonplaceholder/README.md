# JSONPlaceholder

A blocking client for [JSONPlaceholder](https://jsonplaceholder.typicode.com/),
which needs no API key. Writes are simulated by the service and do not persist.

```python
from jsonplaceholder import CreatePost, JSONPlaceholder, Post, UpdatePost

with JSONPlaceholder() as api:
    post    = api.posts.retrieve(1)                       # Post
    created = api.posts.create(CreatePost("Example", "Hello", user_id=1))
    api.posts.update(1, UpdatePost(title="Only the title is sent"))
    todos   = api.todos.list(user_id=1, completed=False)  # dictionaries

    # An endpoint nothing declares:
    first = api.request("GET", "/posts", list[Post], params={"_limit": 1})
```

`posts` answers in standard-library dataclasses. The other namespaces
share one `Collection` base and answer in dictionaries. All of them
provide `list`, `retrieve`, `create`, `update` and `delete`; see
`collection.py` and `posts.py` for the exact set.

To run a short live demonstration from `endpoint/` in PowerShell:

```powershell
$env:PYTHONPATH = "src;examples"
python -m jsonplaceholder
```

Its deterministic tests are `tests/test_jsonplaceholder.py`.
