"""Runs every Python sample in the README and the documentation.

A page's samples share one namespace, in order. A line whose comment names
one of Endpoint's errors has to raise it.
"""
from __future__ import annotations
from ast import PyCF_ALLOW_TOP_LEVEL_AWAIT as AWAITS
from inspect import isawaitable, isclass
from textwrap import indent
from types import ModuleType
import ast
import asyncio
import re
import sys

import pytest

from endpoint import HTTPXTransport
import endpoint
from endpoint.testing import (
    AsyncMockTransport,
    check_operations,
    MockTransport,
)

from preludes import COMMON, PAGES
from test_docs import ROOT


FENCE  = re.compile(r"^```python\n(.*?)^```", re.DOTALL | re.MULTILINE)
RAISES = re.compile(r"#\s*(\w+Error)\b")

CLIENTS   = (endpoint.Client, endpoint.AsyncClient)
FRAGMENTS = {
    "options[\"headers\"] =": "two lines from inside a constructor",
}
"""How a sample that cannot run alone starts, and why it cannot."""


BROKEN = {
    "Shop": "shows a mount that is refused",
}
"""Clients a sample declares wrongly on purpose, and how."""


def samples(page):
    return FENCE.findall((ROOT / page).read_text(encoding="utf-8"))


def whole(sample):
    """Return a sample as a module, a bare declaration put inside a class."""
    if not re.match(r"@(operation|namespace|resource)|FEED =", sample):
        return sample
    if "def " not in sample:
        sample = "".join(
            f"{line}\ndef sample{at}(self, server_id: str) -> Server: ...\n"
            for at, line in enumerate(sample.splitlines())
        )
    lines  = sample.splitlines(keepends=True)
    ending = max(
        at for at, line in enumerate(lines)
        if re.search(r"\.\.\.\s*(#.*)?$", line)
    )
    start  = next(at for at, line in enumerate(lines) if line.startswith("@"))
    inside = indent("".join(lines[start:ending + 1]), "    ")
    parent = "Client" if "@namespace" in sample else "Namespace[Any]"
    return "".join((
        *lines[:start], f"class Sample({parent}):\n{inside}\n",
        *lines[ending + 1:],
    ))


async def run(code, scope):
    """Run one sample a statement at a time."""
    lines = code.splitlines()
    for node in ast.parse(code).body:
        shown  = "\n".join(lines[node.lineno - 1:node.end_lineno])
        raised = RAISES.search(shown)
        if raised is None and node.end_lineno < len(lines):
            raised = re.match(r"# (\w+Error):", lines[node.end_lineno])
        built = compile(
            ast.Module([node], []), "sample", "exec",
            AWAITS | annotations.compiler_flag,
        )
        if raised is None:
            await finish(built, scope)
            continue
        with pytest.raises(getattr(endpoint, raised[1])):
            await finish(built, scope)


async def finish(built, scope):
    value = eval(built, scope)
    if isawaitable(value):
        await value


def test_every_page_with_a_sample_is_run():
    pages = [ROOT / "README.md", *ROOT.glob("docs/**/*.md")]
    found = {
        page.relative_to(ROOT).as_posix() for page in pages if samples(page)
    }
    assert found == set(PAGES)


@pytest.mark.parametrize("page", PAGES)
def test_the_samples_run(page, monkeypatch):
    module = ModuleType("samples")
    monkeypatch.setitem(sys.modules, "samples", module)
    scope  = module.__dict__
    for kind, transport in zip(CLIENTS, (MockTransport, AsyncMockTransport)):
        # Nothing here may reach a network, whatever host a sample names.
        monkeypatch.setattr(kind, "HOST", "https://api.test")
        monkeypatch.setattr(
            kind, "default_transport",
            lambda self, made=transport: made(fallback=scope["answer"]),
        )
    exec(COMMON + PAGES[page], scope)
    monkeypatch.setattr(
        HTTPXTransport, "send", lambda self, request: scope["answer"](request),
    )
    before = set(scope)

    async def go():
        for sample in samples(page):
            if not sample.startswith(tuple(FRAGMENTS)):
                await run(whole(sample), scope)
    asyncio.run(go())

    for name in set(scope) - before:
        shown = scope[name]
        if name.startswith("test_"):
            shown()
        elif (isclass(shown) and issubclass(shown, CLIENTS)
                and name not in BROKEN):
            try:
                client = shown()
            except TypeError:
                client = shown("made-up")   # one asking for a token
            check_operations(client)
