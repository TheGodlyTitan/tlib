"""Covers the generator that writes a blocking tree from an awaited one."""
from __future__ import annotations
import runpy
import sys

import pytest

from endpoint.twin import main, write_twin


AWAITED = '''"""Holds `AsyncThing`."""
from endpoint import AsyncClient, AsyncStream, paginate_async


class AsyncThing(AsyncClient):
    async def __aenter__(self) -> Awaitable[int]:
        async with self.lock:
            async for page in paginate_async(first, token, fetch):
                await page.read()
        return asynchronous
'''

BLOCKING = '''# Generated from aio.py by endpoint.twin. Edit that file instead.
"""Holds `Thing`."""
from endpoint import Client, Stream, paginate


class Thing(Client):
    def __enter__(self) -> int:
        with self.lock:
            for page in paginate(first, token, fetch):
                page.read()
        return asynchronous
'''


@pytest.fixture
def files(tmp_path):
    source, target = tmp_path / "aio.py", tmp_path / "client.py"
    source.write_text(AWAITED, encoding="utf-8")
    return source, target


def test_every_awaited_form_is_rewritten():
    assert write_twin(AWAITED, "aio.py") == BLOCKING


def test_a_twin_is_written_then_checked(files, capsys):
    source, target = files
    check = ["--check", str(source), str(target)]

    assert main(check) == 1
    assert not target.exists()
    assert "out of date" in capsys.readouterr().out

    assert main([str(source), str(target)]) == 0
    assert target.read_bytes() == BLOCKING.encode()
    assert main(check) == 0

    target.write_text(BLOCKING + "edited", encoding="utf-8")
    assert main(check) == 1


def test_the_module_runs_from_a_command_line(files, monkeypatch):
    source, target = files
    monkeypatch.setattr(sys, "argv", ["twin", str(source), str(target)])
    monkeypatch.delitem(sys.modules, "endpoint.twin")
    with pytest.raises(SystemExit) as ended:
        runpy.run_module("endpoint.twin", run_name="__main__")
    assert ended.value.code == 0
    assert target.exists()
