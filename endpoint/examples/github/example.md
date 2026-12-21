# GitHub — Example specification

A slice of the GitHub REST API: one repository and what is in it.

| | |
|---|---|
| Host | `https://api.github.com`; files upload to `https://uploads.github.com` |
| Authentication | Bearer token, optional |

## Structure

```text
GitHub / AsyncGitHub
└── repositories        bound by owner and repo; retrieve
    ├── issues          list, retrieve, create
    ├── pulls           list, retrieve
    └── releases        list, latest, download
        └── uploads     create, on its own host
```

## Contracts

- `X-GitHub-Api-Version` and `Accept` go with every request.
- The next page is in the `Link` header, at a different path.
- A 403 means either no permission or a spent allowance.
- A file download redirects to storage on another origin, which must not
  receive the token.

## Usage

```python
with GitHub(token) as api:
    repo = api.repositories.bind(owner="cli", repo="cli")
    repo.retrieve()
    first = repo.issues.list()
    for page in api.pages(first, Result[list[Issue]]):
        print(page.response.headers["x-ratelimit-remaining"])
```

## Concepts explored

Optional credentials, header pagination, rate limits, conditional
requests, several hosts, redirects, and both modes from one source.

## Tests

`tests/test_github.py`. People's names and issue titles in the fixtures are placeholders.
