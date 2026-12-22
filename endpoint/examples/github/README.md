# GitHub

A client for part of the [GitHub REST API](https://docs.github.com/en/rest): a
repository with its issues, pull requests and releases. `GitHub` is blocking
and `AsyncGitHub` is awaited, with the same operations.

## Setup

From the workspace root:

```bash
pip install -e "./endpoint[pydantic]"
PYTHONPATH=endpoint/examples python your_script.py
```

A token is optional. Without one, only public data can be read, at a much lower
rate limit. PyGithub is also imported as `github`, so the two cannot be used
together.

## Usage

Bind a repository once, then work inside it:

```python
from github import CreateIssue, GitHub

with GitHub(token) as api:
    repo = api.repositories.bind(owner="cli", repo="cli")
    print(repo.retrieve().stargazers_count)

    for page in repo.issues.list.pages(state="all", labels=["bug"]):
        for issue in page.value:
            print(issue.number, issue.title)

    repo.issues.create(CreateIssue(title="Found a bug"))
```

```python
from github import AsyncGitHub

async with AsyncGitHub(token) as api:
    repo    = api.repositories.bind(owner="cli", repo="cli")
    release = await repo.releases.latest()
```

## Operations

All of them are reached from a bound repository.

| Call | Returns |
|---|---|
| `retrieve()` | `Repository` |
| `issues.list(state, labels, per_page)` | `Result[list[Issue]]` |
| `issues.retrieve(number)` | `Issue` |
| `issues.create(body)` | `Issue` |
| `pulls.list(state, per_page)` | `Result[list[PullRequest]]` |
| `pulls.retrieve(number)` | `PullRequest` |
| `releases.list(per_page)` | `Result[list[Release]]` |
| `releases.latest()` | `Release` |
| `releases.download(asset_id)` | The file as an unread stream |
| `releases.uploads.bind(release_id=...).create(name, body, content_type)` | `Asset` |

A listing returns a `Result`: the records are in `value` and the headers in
`response.headers`. Each listing also has `.pages(...)`, which follows GitHub's
`Link` header.

## Behaviour

- **Issues include pull requests.** `Issue.is_pull_request` tells them apart.
- **Downloads.** GitHub redirects to storage on another host. The redirect is
  followed and the token is not sent there.
- **Uploads** go to `uploads.github.com`.

## Rate limits

GitHub answers a spent allowance with 403 or 429, and both raise
`RateLimitError`. Any other 403 is a `ForbiddenError`. Nothing is retried unless
you ask. This policy waits until the allowance resets, for up to two minutes:

```python
from endpoint import RateLimitReset, RetryPolicy

retry = RetryPolicy(max_delay=120, reset_after=RateLimitReset())

with GitHub(token, retry=retry) as api:
    ...
```

Other failures raise Endpoint's exception for their status, with GitHub's
message in `detail`.

## Development

`client.py` is generated from `aio.py` by `python -m endpoint.twin`. Edit `aio.py`.

```bash
pytest examples/github/tests              # from endpoint/, no network
```
