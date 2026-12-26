"""One scenario, run by the old SDK and by this one, and compared.

Each SDK runs in its own process, since both are imported as `scrydex`. The
old one runs on the interpreter this environment was made from, and the tests
are skipped if that one lacks its dependencies.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import subprocess
import sys

import pytest

from support.cases import with_includes, without_includes
from support.payloads import payload

from .server import serving

if TYPE_CHECKING:
    from collections.abc import Callable


HERE = Path(__file__).parent
NEW  = HERE.parents[1] / "src"
OLD  = HERE.parents[2] / "scrydex" / "src"

OLD_PYTHON = sys._base_executable

BASE = "/pokemon/v1"

type Steps = dict[str, dict[str, Any]]


def run(python: str, source: Path, folder: Path, *args: str) -> str:
    """Run Python on one SDK's source, away from any real setting."""
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("SCRYDEX_", "PYTHON", "VIRTUAL_ENV"))
    }
    for name in ("LOCALAPPDATA", "XDG_CACHE_HOME", "USERPROFILE", "HOME"):
        environment[name] = str(folder)
    environment["PYTHONPATH"]          = str(source)
    # Bytecode is kept, but never inside either SDK's folder.
    environment["PYTHONPYCACHEPREFIX"] = str(folder.parent / "bytecode")
    environment["PYTHONUTF8"]          = "1"
    done = subprocess.run(
        [python, *args],
        cwd=folder, env=environment, capture_output=True, encoding="utf-8",
        timeout=120, check=False,
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def served() -> dict[str, Any]:
    """Return a game of 150 cards in one expansion."""
    card      = with_includes(payload("card"))
    expansion = {**card["expansion"], "id": "me1"}
    card     |= {"id": "me1-1", "expansion": expansion}
    cards     = [
        {**card, "id": f"me1-{n}", "expansion_sort_order": n}
        for n in range(1, 151)
    ]
    products  = [
        {**payload("product"), "id": f"p{n}", "expansion": expansion}
        for n in range(1, 131)
    ]
    listings  = [
        {**payload("listing"), "id": f"00000000-0000-4000-8000-{n:012}"}
        for n in range(1, 111)
    ]
    bare      = {**without_includes(card), "expansion_sort_order": 900}
    return {
        f"{BASE}/cards":                cards,
        f"{BASE}/cards/me1-1":          cards[0],
        f"{BASE}/cards/nameless":       {**card, "id": "nameless", "name": None},
        f"{BASE}/cards/priced":         {**bare, "id": "priced"},
        f"{BASE}/expansions":           [
            {**expansion, "id": f"me{n}"} for n in range(1, 121)
        ],
        f"{BASE}/expansions/me1":       expansion,
        f"{BASE}/expansions/me2":       {**expansion, "id": "me2"},
        f"{BASE}/expansions/me1/cards": cards,
        f"{BASE}/expansions/me1/sealed": products[:3],
        f"{BASE}/sealed":               products,
        f"{BASE}/sealed/p1":            products[0],
        f"{BASE}/ja/cards":             cards[:120],
        f"{BASE}/ja/expansions":        [expansion],
        f"{BASE}/cards/me1-1/listings": listings,
    }


@pytest.fixture(scope="module")
def both(
    tmp_path_factory: pytest.TempPathFactory,
) -> Callable[[str], tuple[Steps, Steps]]:
    """Return a function that runs a scenario on each SDK."""
    try:
        run(
            OLD_PYTHON, OLD, tmp_path_factory.mktemp("check"),
            "-c", "import scrydex",
        )
    except (AssertionError, OSError) as exc:
        pytest.skip(f"the old SDK does not run here: {exc}")

    def play(name: str, python: str, source: Path, folder: Path) -> Steps:
        with serving(served()) as address:
            lines = run(
                python, source, folder,
                str(HERE / "scenario.py"), name, address,
                str(folder / "parity.db"),
            ).splitlines()
        steps = [json.loads(line) for line in lines]
        return {step.pop("step"): step for step in steps}

    def compare(name: str) -> tuple[Steps, Steps]:
        folders = [tmp_path_factory.mktemp(name) for _ in range(2)]
        with ThreadPoolExecutor() as pool:
            old = pool.submit(play, name, OLD_PYTHON, OLD, folders[0])
            new = pool.submit(play, name, sys.executable, NEW, folders[1])
            return old.result(), new.result()

    return compare


def differing(old: Steps, new: Steps) -> dict[str, tuple[Any, Any]]:
    """Return the steps the SDKs disagree on."""
    assert old.keys() == new.keys()
    return {
        name: (old[name], new[name])
        for name in old
        if old[name] != new[name]
    }


def test_reads(both: Callable[[str], tuple[Steps, Steps]]):
    old, new = both("reads")
    assert differing(old, new) == {}
    assert sum(len(step["requests"]) for step in new.values()) > 0


def test_failures(both: Callable[[str], tuple[Steps, Steps]]):
    old, new = both("failures")
    # SDK-01: the old one answers with the stored body once the row expires.
    assert differing(old, new).keys() == {"an expired row"}
    assert old["an expired row"]["requests"] == []
    assert new["an expired row"]["returned"]["name"] == "Changed"


def test_searches(both: Callable[[str], tuple[Steps, Steps]]):
    old, new = both("searches")
    # The old one reports a limited walk as complete whenever the last page
    # it read held the rest of the matches.
    assert differing(old, new).keys() == {"api, limit 101"}
    assert old["api, limit 101"]["returned"]["complete"] is True
    assert new["api, limit 101"]["returned"]["complete"] is False
    assert any("q" in dict(query) for _, query in new["several terms"]["requests"])


def test_syncs(both: Callable[[str], tuple[Steps, Steps]]):
    old, new = both("syncs")
    # SDK-03: the old one takes a language for a kind of record.
    assert differing(old, new).keys() == {"rows held"}
    held = [each["rows held"]["returned"] for each in (old, new)]
    assert held[0]["tables"] == held[1]["tables"]
    assert ["pokemon", "ja", "expansions", 1, []] in held[0]["coverage"]
    assert ["pokemon", "expansions", "", 1, []] in held[1]["coverage"]
    assert new["everything"]["returned"] == [150, 120, 0]


def test_events(both: Callable[[str], tuple[Steps, Steps]]):
    old, new = both("events")
    # SDK-01: the old one answers with the price from before the event.
    assert differing(old, new).keys() == {"raw prices"}
    assert old["raw prices"]["requests"] == []
    assert new["raw prices"]["returned"]["name"] == "Changed"
