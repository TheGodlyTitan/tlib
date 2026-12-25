from __future__ import annotations

import pytest

from scrydex.api import ApiPath


@pytest.mark.parametrize(
    ("path", "resource", "id", "language", "is_collection"),
    [
        ("/pokemon/v1/cards",                 "cards",    "",      None, True),
        ("/pokemon/v1/cards/me1-1",           "cards",    "me1-1", None, False),
        ("/pokemon/v1/cards/cards",           "cards",    "cards", None, False),
        ("/pokemon/v1/sealed",                "sealed",   "",      None, True),
        ("/pokemon/v1/expansions/me1/cards",  "cards",    "me1",   None, True),
        ("/pokemon/v1/cards/me1-1/listings",  "listings", "me1-1", None, True),
        # SDK-03: the language was read as the resource.
        ("/pokemon/v1/ja/cards",              "cards",    "",      "ja", True),
        ("/pokemon/v1/ja/expansions",         "expansions", "",    "ja", True),
        ("/pokemon/v1/cards/no%20such",       "cards",    "no such", None, False),
    ],
)
def test_a_path_is_read_back_into_its_parts(
    path:          str,
    resource:      str,
    id:            str,
    language:      str | None,
    is_collection: bool,
):
    assert ApiPath.parse(path) == ApiPath(
        "pokemon", resource, id, language, is_collection,
    )
