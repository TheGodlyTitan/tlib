"""Holds the GitHub models, as Pydantic models.

Each declares the fields this example reads. Pydantic ignores the rest,
which on a repository is close to a hundred.
"""
from __future__ import annotations
from datetime import datetime

from pydantic import BaseModel


__all__ = (
    "CreateIssue",
    "PullRequest",
    "Repository",
    "Account",
    "Release",
    "Branch",
    "Asset",
    "Issue",
    "Label",
)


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
    """One issue. The API lists pull requests here too."""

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
