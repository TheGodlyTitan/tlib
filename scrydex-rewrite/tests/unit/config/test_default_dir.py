"""The rewrite's cache folder is its own, never the current SDK's."""
from __future__ import annotations
from pathlib import Path
import sys

import pytest

from scrydex.config import (
    default_cache_dir,
    default_cache_db,
    ScrydexConfig,
)


@pytest.mark.parametrize("platform", ["win32", "linux", "darwin"])
def test_the_default_folder_is_the_rewrites_own(platform, monkeypatch):
    monkeypatch.setattr(sys, "platform", platform)

    assert default_cache_dir().name == "scrydex-rewrite"


def test_the_default_database_and_images_live_in_it(private_home):
    database = default_cache_db()
    images   = ScrydexConfig().images.resolve_directory()

    assert database.is_relative_to(private_home)
    assert database.parent.name == "scrydex-rewrite"
    assert images.parent == database.parent


@pytest.mark.parametrize("platform, env, parts", [
    ("win32",  {"LOCALAPPDATA": "/local"},  ("/local", "Cache")),
    ("win32",  {},                          ("/home", "AppData", "Local", "Cache")),
    ("darwin", {"XDG_CACHE_HOME": "/xdg"},  ("/home", "Library", "Caches")),
    ("linux",  {},                          ("/home", ".cache")),
    ("linux",  {"XDG_CACHE_HOME": "rel"},   ("/home", ".cache")),
    ("linux",  {"XDG_CACHE_HOME": "/xdg"},  ("/xdg",)),
])
def test_each_system_has_its_own_cache_folder(
    monkeypatch, tmp_path, platform, env, parts,
):
    def rooted(path: str) -> str:
        return path.replace("/", f"{tmp_path.as_posix()}/", 1)

    monkeypatch.setattr("sys.platform", platform)
    monkeypatch.setattr(Path, "home", lambda: Path(rooted("/home")))
    for name in ("LOCALAPPDATA", "XDG_CACHE_HOME"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, rooted(value))
    assert default_cache_dir("app") == Path(rooted(parts[0]), *parts[1:], "app")
