"""Every example's ``main()``, run against the corpus with no network.

Stage 10's exit criterion is that "every example runs against a populated
cache without spending a credit", and this is what proves it rather than
asserting it: each module's ``main()`` is run on ``replay_client``, whose
transport raises if it is reached, so an example that drifts into sending a
request fails here instead of on somebody's account.

``examples/`` is not a package and is not installed, so the modules are
loaded from the repository by path. A clone has them; an installed wheel
does not, and this file skips in that case rather than failing.

Only ``main()`` is run. Every example also holds functions that deliberately
send — ``always_send``, ``the_billed_ones``, ``account_figures`` — and each
one says so in its docstring. They are read, not run.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from scrydex_v1 import Scrydex

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"

pytestmark = pytest.mark.skipif(
    not EXAMPLES.is_dir(), reason="examples/ is not present in an installed package"
)


def _load(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _paths() -> list[Path]:
    return sorted(p for p in EXAMPLES.glob("*.py") if not p.name.startswith("_"))


def test_there_is_an_example_for_every_capability() -> None:
    """Six files, and the README's table has a row for each.

    A seventh example with no row, or a row with no file, is the way this
    set goes stale.
    """
    names = [path.name for path in _paths()]
    assert len(names) == 6, names
    table = (EXAMPLES / "README.md").read_text(encoding="utf-8")
    for name in names:
        assert f"[`{name}`]({name})" in table, f"{name} is not in the README table"


@pytest.mark.anyio
@pytest.mark.parametrize("path", _paths(), ids=lambda p: p.stem)
async def test_an_example_runs_on_a_populated_cache_and_sends_nothing(
    path: Path, replay_client: Scrydex, capsys: pytest.CaptureFixture[str]
) -> None:
    """The criterion, literally.

    ``replay_client``'s transport raises ``BlockedRequest`` when called, so
    reaching the network is a failure with the attempted request attached
    rather than a silent credit.
    """
    module = _load(path)
    await module.main(replay_client)

    output = capsys.readouterr().out
    assert output.strip(), f"{path.name} printed nothing"
    assert "SENTINEL" not in output, f"{path.name} printed a credential"


def test_every_sending_function_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    """A function an example does not call must document that it sends.

    The split between ``main()`` and the rest is the whole safety property
    of this directory, and a new helper that quietly sends would pass the
    test above by never being called. This holds the convention instead.
    """
    sending = {
        "01_get_a_record": ["always_send"],
        "03_cache": ["clearing", "configured"],
        "04_usage_and_budgets": ["budgets", "account_figures"],
        "05_error_handling": ["the_billed_ones"],
        "06_configuration": ["environment_precedence"],
    }
    for stem, names in sending.items():
        module = _load(EXAMPLES / f"{stem}.py")
        capsys.readouterr()
        for name in names:
            doc = getattr(module, name).__doc__ or ""
            assert "Not called by main()" in doc, f"{stem}.{name}"
            assert "**" in doc, f"{stem}.{name} does not say what it costs"
