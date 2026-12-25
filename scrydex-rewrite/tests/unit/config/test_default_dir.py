"""The rewrite's cache folder is its own, never the current SDK's."""
from __future__ import annotations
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
