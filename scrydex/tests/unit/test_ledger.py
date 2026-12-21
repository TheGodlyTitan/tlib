"""Offline checks of the live hooks in isolated pytest sessions."""
from __future__ import annotations
from pathlib import Path
import importlib.util
import shutil
import json

import pytest


TESTS = Path(__file__).parent.parent

ROOT_CONFTEST = (TESTS / "conftest.py").read_text(encoding="utf-8")
LIVE_CONFTEST = (TESTS / "integration" / "conftest.py").read_text(encoding="utf-8")

INI = (
    "\n"
    "[pytest]\n"
    "asyncio_mode = auto\n"
    "asyncio_default_fixture_loop_scope = function\n"
    "addopts = --import-mode=importlib\n"
    "markers =\n"
    "    integration: as pyproject.toml registers it\n"
    "    credits(n): as pyproject.toml registers it\n"
)

UNIT = "def test_a_unit_test(): pass\n"


def make_tree(pytester: pytest.Pytester, live: str) -> None:
    """Build sibling suites with copies of the root and live hooks."""
    pytester.makefile(".ini", tox=INI)

    # A distinct root prevents importlib from reusing the outer conftest.
    tree = pytester.path / "suite"
    (tree / "integration").mkdir(parents=True)
    (tree / "unit").mkdir(parents=True)

    (tree / "conftest.py").write_text(ROOT_CONFTEST, encoding="utf-8")
    (tree / "integration" / "conftest.py").write_text(LIVE_CONFTEST, encoding="utf-8")
    (tree / "integration" / "test_live.py").write_text(live, encoding="utf-8")
    (tree / "unit" / "test_unit.py").write_text(UNIT, encoding="utf-8")


def test_the_tier_is_marked_by_directory_and_the_unit_suite_is_left_alone(pytester):
    """Check that the integration marker selects only the live file."""
    make_tree(pytester, live="def test_a_live_test(): pass\n")

    result = pytester.runpytest("suite", "-m", "integration", "--collect-only", "-q")

    result.stdout.fnmatch_lines(["*1/2 tests collected (1 deselected)*"])
    result.stdout.fnmatch_lines(["suite/integration/test_live.py::test_a_live_test"])


def test_a_file_dropped_into_the_folder_is_in_the_tier_without_a_marker(pytester):
    """Exclude unmarked live files from the unit selection."""
    make_tree(pytester, live="def test_unmarked(): pass\n")

    result = pytester.runpytest(
        "suite", "-m", "not integration", "--collect-only", "-q",
    )

    result.stdout.fnmatch_lines(["*1/2 tests collected (1 deselected)*"])
    result.stdout.fnmatch_lines(["suite/unit/test_unit.py::test_a_unit_test"])


PRICES = (
    "\n"
    "from suite.integration.conftest import (\n"
    "    UNKNOWN_COST,\n"
    "    credits_for,\n"
    ")\n"
    "\n"
    "\n"
    "def test_a_path_is_priced_from_the_endpoint_it_names():\n"
    '    assert credits_for("/account/v1/usage") == 0\n'
    "\n"
    '    assert credits_for("/pokemon/v1/cards/me2-125") == 1\n'
    '    assert credits_for("/pokemon/v1/expansions/m6a_ja") == 1\n'
    '    assert credits_for("/pokemon/v1/sealed/me1-s1") == 1\n'
    "\n"
    '    assert credits_for("/pokemon/v1/cards/base1-4/listings") == 1\n'
    "\n"
    '    assert credits_for("/pokemon/v1/cards/base1-4/price_history") == 3\n'
    "\n"
    '    assert credits_for("/somewhere/v1/new") == UNKNOWN_COST\n'
)


def test_the_usage_endpoint_is_free_and_the_rest_are_priced_per_endpoint(pytester):
    """Check free, priced and unknown endpoints in the copied hooks."""
    make_tree(pytester, live=PRICES)

    result = pytester.runpytest("suite/integration", "-q")

    result.assert_outcomes(passed=1)


OVERSPEND = (
    "\n"
    "import pytest\n"
    "\n"
    "from suite.integration.conftest import LEDGER\n"
    "\n"
    "\n"
    "@pytest.mark.credits(1)\n"
    "def test_spends_two_having_declared_one():\n"
    '    LEDGER.count("/pokemon/v1/cards/me2-125")\n'
    '    LEDGER.count("/pokemon/v1/cards/base1-4")\n'
)

UNDERSPEND = (
    "\n"
    "import pytest\n"
    "\n"
    "from suite.integration.conftest import LEDGER\n"
    "\n"
    "\n"
    "@pytest.mark.credits(2)\n"
    "def test_spends_one_having_declared_two():\n"
    '    LEDGER.count("/pokemon/v1/cards/me2-125")\n'
)


def test_a_test_that_sent_more_than_it_declared_fails(pytester):
    """Check that overspending fails the test and appears in the receipt."""
    make_tree(pytester, live=OVERSPEND)

    result = pytester.runpytest("suite/integration", "-q")

    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*declared 1 credit(s) and spent 2*"])
    result.stdout.fnmatch_lines(["*2 spent /   1 declared*"])


def test_a_test_that_sent_less_than_it_declared_passes(pytester):
    """Allow spending below the declaration and report the actual cost."""
    make_tree(pytester, live=UNDERSPEND)

    result = pytester.runpytest("suite/integration", "-q")

    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*1 spent /   2 declared*"])


def test_a_session_over_the_credit_cap_is_refused_at_collection(pytester):
    """Check that excess declarations stop collection before execution."""
    make_tree(
        pytester,
        live=(
            "import pytest\n"
            "\n"
            "\n"
            "@pytest.mark.credits(3)\n"
            "def test_declares_three():\n"
            '    raise AssertionError("must not run")\n'
        ),
    )

    result = pytester.runpytest("suite/integration", "--credits", "2", "-q")

    assert result.ret == pytest.ExitCode.USAGE_ERROR
    result.stderr.fnmatch_lines(["*declares 3 credits and --credits is 2*"])
    result.stdout.fnmatch_lines(["*no tests ran*"])


def test_a_session_inside_the_credit_cap_is_allowed(pytester):
    """Allow a session that declares exactly the credit cap."""
    make_tree(
        pytester,
        live=(
            "import pytest\n"
            "\n"
            "\n"
            "@pytest.mark.credits(2)\n"
            "def test_declares_two(): pass\n"
        ),
    )

    result = pytester.runpytest("suite/integration", "--credits", "2", "-q")

    result.assert_outcomes(passed=1)


NEEDS_CREDENTIALS = (
    "\n"
    "import pytest\n"
    "\n"
    'pytestmark = pytest.mark.asyncio(loop_scope="session")\n'
    "\n"
    "\n"
    "@pytest.mark.credits(0)\n"
    "async def test_wants_a_live_client(scrydex):\n"
    '    raise AssertionError("the fixture should have skipped before this ran")\n'
)


def test_the_live_client_skips_rather_than_fails_without_credentials(
    pytester, monkeypatch,
):
    """Check that missing credentials cause a skip without a receipt."""
    # Pytester runs in a temporary directory without a local ``.env``.
    monkeypatch.delenv("SCRYDEX_API_KEY", raising=False)
    monkeypatch.delenv("SCRYDEX_TEAM_ID", raising=False)
    make_tree(pytester, live=NEEDS_CREDENTIALS)

    result = pytester.runpytest("suite/integration", "-q", "-rs")

    result.assert_outcomes(skipped=1)
    result.stdout.fnmatch_lines(
        ["*set neither in the environment nor in a .env*"],
    )
    assert "credits" not in result.stdout.str().split("short test summary")[0]


def test_the_refresh_is_not_collected_without_its_flag(pytester):
    """Exclude refresh credits from the cap unless refresh is requested."""
    make_tree(pytester, live="def test_a_live_test(): pass\n")
    (pytester.path / "suite" / "integration" / "test_refresh.py").write_text(
        "import pytest\n"
        "\n"
        "\n"
        "@pytest.mark.credits(11)\n"
        "def test_refreshes():\n"
        '    raise AssertionError("must not run")\n',
        encoding="utf-8",
    )

    without = pytester.runpytest("suite/integration", "--collect-only", "-q")
    with_flag = pytester.runpytest(
        "suite/integration", "--refresh-payloads", "--collect-only", "-q",
    )

    without.stdout.fnmatch_lines(["*1 test collected*"])
    with_flag.stdout.fnmatch_lines(["*2 tests collected*"])

    inside = pytester.runpytest("suite/integration", "--credits", "1", "--collect-only")
    assert inside.ret == pytest.ExitCode.OK


def refresh_module():
    """Load a separate refresh module so its payload path can change."""
    path   = TESTS / "integration" / "test_refresh.py"
    spec   = importlib.util.spec_from_file_location("_refresh_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_refresh_rewrites_a_payload_byte_for_byte_when_nothing_changed(tmp_path):
    """Check that rewriting unchanged records preserves every byte."""
    module   = refresh_module()
    original = module.PAYLOADS

    copy = tmp_path / "payloads"
    shutil.copytree(original, copy)
    module.PAYLOADS = copy

    names = sorted(
        p.relative_to(original).with_suffix("").as_posix()
        for p in original.rglob("*.json")
    )
    assert len(names) == 11

    for name in names:
        before = (original / f"{name}.json").read_bytes()
        module.write(name, json.loads(before))
        assert (copy / f"{name}.json").read_bytes() == before, name
