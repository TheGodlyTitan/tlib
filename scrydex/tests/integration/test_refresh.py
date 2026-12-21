"""Opt-in replacement of recorded responses without model validation.

Notes
-----
``tests/README.md`` describes how to review the diff before testing.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import json

import pytest

from scrydex.pokemon.listings import PokemonListingsResource
from scrydex.core.expansions import ExpansionsResource
from scrydex.core.products import ProductsResource
from scrydex.core.cards import CardsResource
from scrydex.core import Namespace
from scrydex.lib import TCG

from support.payloads import PAYLOADS

if TYPE_CHECKING:
    from typing import Any
    from pathlib import Path


pytestmark = pytest.mark.asyncio(loop_scope="session")


def url(tcg: str, *parts: str) -> str:
    """Build a versioned API path for a game."""
    return "/".join(("", tcg, Namespace.API_VERSION, *parts))


CARDS      = CardsResource.PATH
EXPANSIONS = ExpansionsResource.PATH
SEALED     = ProductsResource.PATH
LISTINGS   = PokemonListingsResource.PATH

GRADED_CARD_ID: str | None = None
"""A card with prices and a population report, or `None` to skip it."""

TABLE: tuple[tuple[str, str], ...] = (
    ("card",              url(TCG.POKEMON,   CARDS,      "me2-125")),
    ("expansion",         url(TCG.POKEMON,   EXPANSIONS, "m6a_ja")),
    ("listing",           url(TCG.POKEMON,   CARDS, "zsv10pt5-105", LISTINGS)),
    ("product",           url(TCG.POKEMON,   SEALED,     "me1-s1")),
    ("gundam/card",       url(TCG.GUNDAM,    CARDS,      "EXBP-002")),
    ("lorcana/card",      url(TCG.LORCANA,   CARDS,      "HYPC-1")),
    ("mtg/card",          url(TCG.MTG,       CARDS,      "KTK-214")),
    ("one_piece/card",    url(TCG.ONE_PIECE, CARDS,      "EB05-002")),
    ("riftbound/card",    url(TCG.RIFTBOUND, CARDS,      "RAD-R01")),
    ("one_piece/product", url(TCG.ONE_PIECE, SEALED,     "EB05-s1")),
)
"""Payload names and reconstructed paths, one credit per request.

Record IDs must match the files that supply the unit fixtures.

Notes
-----
``tests/README.md`` describes synthetic product data and missing prices.
"""


def write(name: str, record: Any) -> None:
    """Overwrite a payload using its newline and Unicode escape conventions.

    New or empty files use CRLF, escaped non-ASCII and a final newline.

    Parameters
    ----------
    name : `str`
        Path relative to the payload directory without the ``.json`` suffix.
    """
    path: Path = PAYLOADS / f"{name}.json"

    was      = path.read_bytes() if path.exists() else b""
    newline  = "\n" if was and b"\r\n" not in was else "\r\n"
    trailing = "" if was and not was.endswith(newline.encode()) else "\n"
    escape   = not any(byte > 0x7F for byte in was)

    body = json.dumps(record, indent=2, ensure_ascii=escape) + trailing

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body.replace("\n", newline).encode())


@pytest.mark.credits(len(TABLE) + (1 if GRADED_CARD_ID else 0))
async def test_the_payloads_are_refetched_and_rewritten(scrydex, ledger):
    """Replace each payload with a single record without its envelope."""
    rows = list(TABLE)
    if GRADED_CARD_ID is not None:
        rows.append(
            ("graded_card", url(TCG.POKEMON, CARDS, GRADED_CARD_ID)),
        )

    for name, path in rows:
        record = (await scrydex._http.get(path)).data
        # A listings page supplies the latest listing, whose ID can change.
        write(name, record[0] if isinstance(record, list) else record)

    print(
        f"\nrewrote {len(rows)} payload(s) for {ledger.credits} credit(s). "
        "Read `git diff tests/support/payloads/` before committing, then "
        "run `pytest`.",
    )
