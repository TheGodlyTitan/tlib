"""Checks that the documentation still describes the code."""
from __future__ import annotations
from pathlib import Path
import ast
import re

import pytest

import endpoint
import endpoint.testing


ROOT   = Path(__file__).parents[1]
PUBLIC = {
    "endpoint":         endpoint,
    "endpoint.testing": endpoint.testing,
}
PAGES  = [
    page for page in [
        ROOT / "README.md",
        *ROOT.glob("docs/**/*.md"),
        *ROOT.glob("examples/*/*.md"),
    ]
    if page.exists()
]


@pytest.mark.parametrize("page", PAGES, ids=lambda p: str(p.relative_to(ROOT)))
def test_links_resolve_and_imports_exist(page):
    text  = page.read_text(encoding="utf-8")
    prose = re.sub(r"^```.*?^```", "", text, flags=re.DOTALL | re.MULTILINE)
    for target in re.findall(r"\]\(([^)#\s]+)", prose):
        if "://" not in target:
            assert (page.parent / target).exists(), target

    for block in re.findall(r"```python\n(.*?)```", text, re.DOTALL):
        try:
            tree = ast.parse(block)
        except SyntaxError:
            continue        # a fragment, such as one parameter
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.level:
                continue
            module = node.module or ""
            if module.partition(".")[0] != "endpoint":
                continue
            assert module in PUBLIC, f"{module} is not a public module"
            for name in node.names:
                assert name.name in PUBLIC[module].__all__, name.name


def test_the_reference_names_every_export():
    text    = (ROOT / "docs/reference.md").read_text(encoding="utf-8")
    missing = [n for n in endpoint.__all__ if f"| `{n}` |" not in text]
    assert not missing


def test_the_getting_started_example_runs():
    text   = (ROOT / "docs/getting-started.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```python\n(.*?)```", text, re.DOTALL)

    scope: dict[str, object] = {}
    client, _, _ = blocks[0].partition("with Blog()")
    exec(client, scope)
    exec(blocks[1], scope)
