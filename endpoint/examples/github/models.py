"""Holds the GitHub models, as Pydantic models.

Each declares the fields this example reads. Pydantic ignores the rest,
which on a repository is close to a hundred.
"""
from __future__ import annotations
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


__all__ = (
    "CreateIssue",
    "PullRequest",
    "Repository",
    "IssueState",
    "Account",
    "Release",
    "Branch",
    "Asset",
    "Issue",
    "Label",
)


type IssueState = Literal["open", "closed", "all"]
"""Which issues or pull requests a listing holds."""


class Account(BaseModel):
    """A user or an organisation."""

    id:    int
    login: str
    type:  str


class Repository(BaseModel):
    """One repository."""

    id:               int
    name:             str
    full_name:        str
    private:          bool
    fork:             bool
    archived:         bool
    default_branch:   str
    stargazers_count: int
    owner:            Account
    description:      str | None = None
    language:         str | None = None


class Label(BaseModel):
    """One issue label."""

    name: str


class Issue(BaseModel):
    """One issue. The API lists pull requests here too.

    Attributes
    ----------
    pull_request : `dict[str, object]` | `None`
        Links to the pull request this is. `None` for a plain issue.
    """

    id:         int
    number:     int
    title:      str
    state:      str
    user:       Account | None
    labels:     list[Label]
    comments:   int
    created_at: datetime
    closed_at:  datetime | None = None
    body:       str | None      = None

    pull_request: dict[str, object] | None = None

    @property
    def is_pull_request(self) -> bool:
        """Return whether this is a pull request and not an issue."""
        return self.pull_request is not None


class CreateIssue(BaseModel):
    """An issue to open."""

    title:  str
    body:   str | None       = None
    labels: list[str] | None = None


class Branch(BaseModel):
    """One side of a pull request."""

    ref: str
    sha: str


class PullRequest(BaseModel):
    """One pull request."""

    id:     int
    number: int
    title:  str
    state:  str
    draft:  bool
    head:   Branch
    base:   Branch


class Asset(BaseModel):
    """One file attached to a release."""

    id:                   int
    name:                 str
    size:                 int
    content_type:         str
    browser_download_url: str


class Release(BaseModel):
    """One release and its files."""

    id:         int
    tag_name:   str
    draft:      bool
    prerelease: bool
    assets:     list[Asset]
    name:       str | None = None
