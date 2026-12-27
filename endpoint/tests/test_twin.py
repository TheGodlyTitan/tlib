"""Covers the generator that writes a blocking tree from an awaited one."""
from __future__ import annotations
import runpy
import sys

import pytest

from endpoint.twin import main, write_twin


AWAITED = '''"""Holds `AsyncThing`, the async way of MyAsyncThing and Asynchronous é."""
from endpoint import AsyncClient, AsyncStream, paginate_async


class AsyncThing(AsyncClient):
    async def __aenter__(self) -> Awaitable[int]:
        async with self.lock:
            async for page in paginate_async(first, token, fetch):
                await page.read()
        return asynchronous  # xawait y
'''

BLOCKING = '''# Generated from aio.py by endpoint.twin. Edit that file instead.
"""Holds `Thing`, the async way of MyAsyncThing and Asynchronous é."""
from endpoint import Client, Stream, paginate


class Thing(Client):
    def __enter__(self) -> int:
        with self.lock:
            for page in paginate(first, token, fetch):
                page.read()
        return asynchronous  # xawait y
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


@pytest.mark.parametrize("line, said", [
    ("await asyncio.sleep(1)", "asyncio.sleep"),
    ("from asyncio import sleep", "asyncio"),
    ("await stream.aclose()", "aclose"),
    ("await(f())", "async or await"),
    ("x: Awaitable[a[b[c[d]]]]", "Awaitable"),
    ("x: typing.Awaitable[a[b[c[d]]]]", "Awaitable"),
    ("x: t.Awaitable[a[b[c[d]]]]", "Awaitable"),
    ("x: collections.abc.Awaitable[a[b[c[d]]]]", "Awaitable"),
    ("x = (", "not valid Python"),
    ("async  def g(): pass", "async or await"),
    ("import asyncio as aio", "asyncio"),
    ("from contextlib import aclosing", "aclosing"),
    ("with contextlib.aclosing(x): pass", "aclosing"),
    ("from asyncio.queues import Queue", "asyncio"),
    ("import asyncio.tasks as t", "asyncio"),
    ("with c.aclosing(x): pass", "aclosing"),
    ('get("/exports/generate_async")', "rename '/exports/generate_async'"),
    ('q(alias="mode_async")', "rename 'mode_async'"),
    ('x = f"{y}/run_async"', "rename '/run_async'"),
    ("def g(run_async: bool = True): pass", "rename 'run_async'"),
    ("run_async: bool = True", "rename 'run_async'"),
    ("dict(run_async=True)", "rename 'run_async'"),
    ('raise ValueError("please await approval")', "rename 'please await approval'"),
    ('x = "async with care"', "rename 'async with care'"),
    ('x = "an async for loop"', "rename 'an async for loop'"),
    ('x = "async def f"', "rename 'async def f'"),
    ('x = b"mode=fetch_async"', "rename b'mode=fetch_async'"),
    ('x = b"await approval"', "rename b'await approval'"),
    ('x = b"async with care"', "rename b'async with care'"),
    ('x = b"AsyncBooks"', "rename b'AsyncBooks'"),
    ("await builtins.anext(x)", "anext has no blocking form"),
    ("async for y in builtins.aiter(x): pass", "aiter has no blocking form"),
    ("await (anext)(x)", "anext has no blocking form"),
    ("await anext (x)", "anext has no blocking form"),
    ("f = anext", "anext has no blocking form"),
    ("f = anext_async", "anext has no blocking form"),
    ("use(source=aiter)", "aiter has no blocking form"),
    ("def g(f=aiter): pass", "aiter has no blocking form"),
    ("def g(x: anext): pass", "anext has no blocking form"),
    ("@anext\n    def g(): pass", "anext has no blocking form"),
    ("x = f'{anext!r}'", "anext has no blocking form"),
    ("from builtins import anext as first", "anext has no blocking form"),
    ("from builtins import anext as next", "anext has no blocking form"),
])
def test_what_has_no_blocking_form_is_refused_with_its_line(files, capsys, line, said):
    source, target = files
    source.write_text(f"async def f():\n    pass\n    {line}\n", encoding="utf-8")
    assert main([str(source), str(target)]) == 1
    printed = capsys.readouterr().out
    assert printed.startswith("aio.py:3: ") and said in printed
    assert not target.exists()


def test_a_name_is_never_made_a_keyword_and_a_nested_type_is_opened():
    body = write_twin(
        "is_async = 1\ndef f() -> Awaitable[dict[str, list[int]]]: ...\n", "aio.py",
    )
    assert body.endswith(
        "\nis_async = 1\ndef f() -> dict[str, list[int]]: ...\n",
    )


@pytest.mark.parametrize("kept", [
    'def f():\n    """Reads fetch_async, await it."""\n',
    'LIMIT = 1\n"""Bounds fetch_async."""\n',
    'def g(is_async=False, **more):\n    g(is_async=True, **more)\n',
    'h = "respond-async"\n',
    'h = b"respond-async, an async task"\n',
    'h = (\n    b"a"  # await the reply\n    b"b"\n)\n',
    'import asyncio\n',
    'import asyncio as asyncio\n',
    "from .asyncio_tools import x\n",
    "from .asyncio.queues import x\n",
    "import contextlib as c\nc.suppress()\n",
])
def test_a_docstring_or_a_keyword_name_is_not_refused(kept):
    assert write_twin(kept, "aio.py").startswith("# Generated from aio.py ")


def test_a_broken_bytes_escape_names_the_source_line() -> None:
    with pytest.raises(ValueError, match="aio.py:2: the twin is not valid Python"):
        write_twin("\nX = b'\\await x'\n", "aio.py")


def test_a_quoted_annotation_is_renamed() -> None:
    body = write_twin('def f() -> "AsyncBooks": ...\n', "aio.py")
    assert body.endswith('\ndef f() -> "Books": ...\n')


@pytest.mark.parametrize("listed", [
    '__all__ = ("fetch_async",)\n',
    '__all__: tuple[str, ...] = ("fetch_async",)\n',
    '__all__ += ["fetch_async"]\n',
])
def test_the_names_a_module_exports_are_renamed(listed):
    body = write_twin(listed, "aio.py")
    assert body.endswith(listed.replace("fetch_async", "fetch"))


@pytest.mark.parametrize("source, result", [
    (
        "from contextlib import asynccontextmanager\n"
        "@asynccontextmanager\n"
        "async def s():\n"
        "    yield 1\n"
        "def go():\n"
        "    with s() as v:\n"
        "        return v\n",
        1,
    ),
    ("async def go():\n    return await anext(aiter([1]))\n", 1),
    (
        "class C:\n"
        "    def __aiter__(self): return self\n"
        "    async def __anext__(self): raise StopAsyncIteration\n"
        "async def go():\n"
        "    async for x in C(): pass\n"
        "    return 'ok'\n",
        "ok",
    ),
    (
        "class P:\n"
        "    def anext(self): return 1\n"
        "def go():\n"
        "    return P().anext()\n",
        1,
    ),
    (
        "class P:\n"
        "    def anext(self): return 1\n"
        "async def go():\n"
        "    return await anext(aiter([1]))\n",
        1,
    ),
    (
        "class P:\n"
        "    if True:\n"
        "        def anext(self): return 1\n"
        "async def go():\n"
        "    return await anext(aiter([1]))\n",
        1,
    ),
    (
        "from builtins import anext\n"
        "async def go():\n"
        "    return await anext(aiter([1]))\n",
        1,
    ),
    ("def next(): return 'mine'\ndef go():\n    return next()\n", "mine"),
    (
        "def iter(x): ...\n"
        "async def go():\n"
        "    return await anext(Ones())\n"
        "class Ones:\n"
        "    async def __anext__(self): return 1\n",
        1,
    ),
    (
        "class P:\n"
        "    async def next(self, items):\n"
        "        return await anext(items)\n"
        "class Ones:\n"
        "    async def __anext__(self): return 1\n"
        "async def go():\n"
        "    return await P().next(Ones())\n",
        1,
    ),
    (
        "from builtins import next\n"
        "async def go():\n"
        "    return await anext(aiter([1]))\n",
        1,
    ),
])
def test_the_twin_of_an_awaited_library_name_runs(source, result):
    made = {"__name__": "made"}
    exec(write_twin(source, "aio.py"), made)
    assert made["go"]() == result


@pytest.mark.parametrize("source, line", [
    ("def aiter(items): return items[::-1]\naiter([1, 2])\n", 2),
    ("async def anext(queue): ...\nasync def go():\n    await anext([1])\n", 3),
    ("def use(anext):\n    return anext()\n", 2),
    ("def go():\n    aiter = list\n    return aiter()\n", 3),
    ("from lib import anext\nanext(1)\n", 2),
    ("from .builtins import anext\nanext(1)\n", 2),
    ("from lib import first as anext\nanext(1)\n", 2),
    ("import lib as aiter\naiter(1)\n", 2),
    ("class anext: ...\nanext()\n", 2),
    ("class anext: ...\nmatch x:\n    case anext(): ...\n", 3),
    ("try: ...\nexcept E as anext:\n    anext()\n", 3),
    ("match x:\n    case [*anext]: anext()\n", 2),
    ("match x:\n    case {**anext}: anext()\n", 2),
    ("def anext_async(queue): ...\nanext_async([1])\n", 2),
    ("class C:\n    def anext(x): return 'mine'\n    y = anext(1)\n", 3),
    ("class C:\n    def aiter(x): ...\n    def f(a=aiter(x)): ...\n", 3),
    ("class C:\n    if x:\n        def anext(x): ...\n    y = [anext(x)]\n", 4),
    ("class C:\n    def anext(x): ...\n    y = [a for a in anext(x)]\n", 3),
])
def test_a_call_of_your_own_that_would_reach_the_builtin_is_refused(source, line):
    said = f"^aio.py:{line}: the twin would call the builtin, not your 'a(iter|next)"
    with pytest.raises(ValueError, match=said):
        write_twin(source, "aio.py")


@pytest.mark.parametrize("source, line, mine", [
    ("async def go(next=None):\n    return await anext(x)\n", 2, "next"),
    ("def iter(x): ...\nasync def go():\n    return aiter(x)\n", 3, "iter"),
    ("async def next(x): ...\nasync def go():\n    await anext(x)\n", 3, "next"),
    ("def next_async(x): ...\nasync def go():\n    await anext(x)\n", 3, "next_async"),
    ("from lib import iter_async\naiter(x)\n", 2, "iter_async"),
    ("from builtins import anext as next\nanext(x)\n", 2, "next"),
    ("class C:\n    def iter(self): ...\n    y = aiter(x)\n", 3, "iter"),
    ("class C:\n    next: int = 0\nanext(x)\n", 3, "next"),
    ("class C:\n    def iter(x): ...\n    def f(a=aiter(x)): ...\n", 3, "iter"),
    ("class C:\n    def iter(x): ...\n    def f() -> aiter(x): ...\n", 3, "iter"),
    ("class C:\n    def next(x): ...\n    async def f() -> anext(x): ...\n", 3, "next"),
    ("class C:\n    def iter(x): ...\n    def f[T: aiter(x)](): ...\n", 3, "iter"),
])
def test_a_builtin_call_your_own_name_would_capture_is_refused(source, line, mine):
    said = f"^aio.py:{line}: the twin would call your '{mine}', not the builtin$"
    with pytest.raises(ValueError, match=said):
        write_twin(source, "aio.py")


def test_a_call_of_your_own_is_not_reported_for_the_name_it_becomes_too() -> None:
    with pytest.raises(ValueError) as refused:
        write_twin("def anext(x): ...\ndef next(x): ...\nanext(1)\n", "aio.py")
    assert str(refused.value) == (
        "aio.py:3: the twin would call the builtin, not your 'anext'"
    )


@pytest.mark.parametrize("kept", [
    "def next(x): ...\ndef go(x):\n    return next(x), x.anext(x)\n",
    "def iter(x): ...\ndef go(x):\n    return iter(x), x.aiter()\n",
    "def anext(queue): ...\n",
    "class anext(Base): ...\n",
    "def use(anext):\n    return dict(anext=1)\n",
    "from lib import anext as first\nf = first\n",
    "from builtins import anext\n",
    "from lib import anext\ndel anext\n",
    "for anext in xs: ...\n",
    "try: ...\nexcept E as anext: ...\n",
    "match x:\n    case [*anext]: ...\n",
    "f = queue.anext\nqueue.aiter = f\n",
    "class P:\n    def anext(self): ...\n    def go(self): return self.anext()\n",
    "import builtins as b\nb.print(q.anext(), b.open(x).anext())\n",
    "import builtins as b\nshow = b.print\nshow.anext()\n",
    "import builtins as b\ndef use(q: Queue = b): return Queue.anext(q)\n",
    "import builtins as b\ndef use(q, b=b): return q.anext()\n",
])
def test_a_name_of_your_own_the_rewrite_leaves_is_written(kept):
    assert write_twin(kept, "aio.py").endswith(f"\n{kept}")


@pytest.mark.parametrize("source, line", [
    ("from lib import anext\nf = anext\n", 2),
    ("def use(aiter):\n    return aiter\n", 2),
    ("def anext(x): ...\n(anext)(x)\n", 2),
    ("def anext(x): ...\nf(\n    anext\n    (x)\n)\n", 3),
    ("def anext_async(x): ...\nf = anext_async\n", 2),
])
def test_your_own_aiter_or_anext_read_as_a_value_is_refused(
    source: str, line: int,
) -> None:
    with pytest.raises(ValueError) as refused:
        write_twin(source, "aio.py")
    said = str(refused.value)
    assert said.startswith(f"aio.py:{line}: a") and "\n" not in said


@pytest.mark.parametrize("named", [
    "import builtins as b",
    "from six.moves import builtins as b",
    "import six.moves.builtins as b",
    "b = builtins",
    "b = c\nc = builtins",
    "a = b = builtins",
    "a, b = 1, builtins",
    "b: object = builtins",
    "(b := builtins)",
    "b = builtins if x else None",
    "for b in (builtins,): ...",
    "with nullcontext(builtins) as b: ...",
    "[b for b in [builtins]]",
    "match builtins:\n    case b: ...",
    "match [builtins]:\n    case [*b]: ...",
    "match {1: builtins}:\n    case {**b}: ...",
    "h.held = builtins\nmatch h:\n    case H(held=b): ...",
    "b = []\nb += [builtins]",
    "def use(x, /, b=builtins): ...",
    "def use(x, *, y, b=builtins): ...",
])
@pytest.mark.parametrize("read", ["b.anext(x)", "self.b.anext(x)", "(b).anext"])
def test_a_name_given_to_builtins_is_followed(named: str, read: str) -> None:
    source = f"{named}\n{read}\n"
    line   = len(source.splitlines())
    with pytest.raises(ValueError) as refused:
        write_twin(source, "aio.py")
    assert str(refused.value) == f"aio.py:{line}: anext has no blocking form"


@pytest.mark.parametrize("source, line", [
    ("(b := builtins).anext(x)\n", 1),
    ("__builtins__.anext(x)\n", 1),
    ("self.b = builtins\nself.b.aiter(x)\n", 2),
    ("builtins.anext = mine\n", 1),
    ("class P:\n    import builtins as b\n"
     "    async def go(self, x): return await self.b.anext(x)\n", 3),
])
def test_the_builtins_module_is_found_where_it_is_reached(
    source: str, line: int,
) -> None:
    with pytest.raises(ValueError, match=f"^aio.py:{line}: a(iter|next) has no"):
        write_twin(source, "aio.py")


@pytest.mark.parametrize("dotted", [
    "typing.Awaitable", "collections.abc.Awaitable", "t.Awaitable",
])
@pytest.mark.parametrize("inner", ["int", "a[b[c]]"])
def test_a_dotted_awaitable_is_opened_whole(dotted, inner):
    body = write_twin(f"def go() -> {dotted}[{inner}]: return 1\n", "aio.py")
    assert body.endswith(f"\ndef go() -> {inner}: return 1\n")


def test_a_source_with_a_byte_order_mark_is_read(files):
    source, target = files
    source.write_text(AWAITED, encoding="utf-8-sig")
    assert main([str(source), str(target)]) == 0
    assert target.read_bytes() == BLOCKING.encode()


def test_a_source_is_not_written_over(files, monkeypatch):
    source, _ = files
    monkeypatch.chdir(source.parent)
    with pytest.raises(SystemExit):
        main([str(source), source.name])
    assert source.read_text(encoding="utf-8") == AWAITED


@pytest.mark.parametrize("source, line, held", [
    ("X = b'Awaitable['\nY = b']'\n", 1, "b'Awaitable['"),
    ("X = 'Awaitable['\nY = ']'\n", 1, "'Awaitable['"),
    ("X = 1\nY = f'Awaitable[{X}'\nZ = ']'\n", 2, "f'Awaitable[{X}'"),
    ("# Awaitable[\nX = ']'\n", 2, "']'"),
])
def test_a_rewrite_that_reaches_out_of_a_literal_is_refused(source, line, held):
    with pytest.raises(ValueError) as refused:
        write_twin(source, "aio.py")
    said = f"aio.py:{line}: the twin would change {held}"
    assert str(refused.value).splitlines()[0] == said


@pytest.mark.parametrize("source, written", [
    ("def f() -> 'Awaitable[Book]': ...\n", "def f() -> 'Book': ...\n"),
    ("X = f'Awaitable[{x}] here'\n", "X = f'{x} here'\n"),
    (
        "def f(x: Awaitable[\n    Literal['a']\n]): ...\n",
        "def f(x: \n    Literal['a']\n): ...\n",
    ),
    ("X = ('Awaitable['\n     'int]')\n", "X = (''\n     'int')\n"),
])
def test_an_awaitable_that_ends_where_it_starts_is_opened(source, written):
    assert write_twin(source, "aio.py").endswith(f"\n{written}")


@pytest.mark.parametrize("source, line", [
    ("import typing as t\nx: t . Awaitable[int]\n", 2),
    ("import typing as t\nx: t. Awaitable[int]\n", 2),
    ("def f(\n    x: abc.\n    Awaitable[int],\n): ...\n", 2),
])
def test_a_dotted_awaitable_with_a_space_at_the_dot_is_refused(source, line):
    said = f"^aio.py:{line}: Awaitable after a space at its dot has no blocking form$"
    with pytest.raises(ValueError, match=said):
        write_twin(source, "aio.py")


def test_prose_before_an_awaitable_is_kept():
    body = write_twin('"""Reads it. Awaitable[int] is what it gives."""\n', "aio.py")
    assert body.endswith('"""Reads it. int is what it gives."""\n')


@pytest.mark.parametrize("source, line, called", [
    ("async def go(q):\n    return await (q.\n        anext())\n", 3, "anext"),
    ("def go(q):\n    return q. aiter()\n", 2, "aiter"),
    ("match x:\n    case lib. anext(): ...\n", 2, "anext"),
])
def test_a_method_call_split_after_its_dot_is_refused(source, line, called):
    said = f"^aio.py:{line}: the twin would rename the method '{called}'$"
    with pytest.raises(ValueError, match=said):
        write_twin(source, "aio.py")


@pytest.mark.parametrize("kept", [
    "def go(q):\n    return (q\n        .anext())\n",
    "def go(q):\n    return q. anext\n",
    "def go(q):\n    return q. anext (1)\n",
])
def test_a_method_the_rewrite_leaves_is_written(kept):
    assert write_twin(kept, "aio.py").endswith(f"\n{kept}")


@pytest.mark.parametrize("line", [
    "def go(self, q): return anext(q)",
    "y = lambda q: anext(q)",
    "y = [anext(q) for q in qs]",
    "y = [1 for a in b for c in anext(q)]",
    "y = {k: anext(q) for q in qs}",
    "if x:\n        def go(self, q): return anext(q)",
    "class Inner:\n        y = anext(q)",
])
def test_code_that_does_not_see_a_class_body_calls_the_builtin(line):
    source = f"class C:\n    def anext(self): ...\n    {line}\n"
    body   = write_twin(source, "aio.py")
    assert body.endswith(f"\n{source.replace('anext(q)', 'next(q)')}")


@pytest.mark.parametrize("name, line, said", [
    ("iter", 7, "the twin would call your 'iter', not the builtin"),
    ("aiter", 7, "the twin would call the builtin, not your 'aiter'"),
])
def test_a_method_its_class_makes_global_is_the_modules(name, line, said):
    source = (
        "class Ones:\n    def __aiter__(self): return self\n"
        "    __anext__ = __aiter__\n"
        f"class C:\n    global {name}\n    def {name}(x): return 'mine'\n"
        "got = aiter(Ones())\n"
    )
    with pytest.raises(ValueError, match=f"^aio.py:{line}: {said}$"):
        write_twin(source, "aio.py")


def test_a_nested_class_sees_the_name_its_outer_class_made_global():
    source = (
        "class C:\n    global iter\n    def iter(x): ...\n"
        "    class D:\n        def f() -> aiter(x): ...\n"
    )
    with pytest.raises(ValueError, match="^aio.py:5: the twin would call your"):
        write_twin(source, "aio.py")


@pytest.mark.parametrize("source, line", [
    ("def f():\n    x_async = 1\n    global x\n    x = 2\n", 2),
    ("X = 1\ndef f(AsyncKind, Kind): ...\n", 2),
    ("def f():\n    AsyncX = 1\n    global X\n    X = 2\n", 3),
])
def test_a_twin_that_does_not_compile_is_refused_with_its_line(source, line):
    compile(source, "aio.py", "exec")
    with pytest.raises(ValueError, match=f"^aio.py:{line}: "):
        write_twin(source, "aio.py")


def test_checking_a_twin_warns_of_nothing_new():
    write_twin("def f():\n    try: ...\n    finally: return 1\n", "aio.py")


@pytest.mark.parametrize("source, line, name", [
    ("async def go(x):\n    x_async = 2\n    return x\n", 2, "x"),
    ("def go():\n    x = 1\n    x_async = 2\n    return x\n", 3, "x"),
    ("def fetch(): ...\nasync def fetch_async(): ...\n", 2, "fetch"),
    ("class C:\n    def go(self): ...\n    def go_async(self): ...\n", 3, "go"),
    ("async def input_async():\n    return input()\n", 1, "input"),
    ("def f(x):\n    def g():\n        x_async = 1\n        return x\n", 3, "x"),
    ("x_async = 1\ndef f(x):\n    return x_async\n", 1, "x"),
    ("import a as x\nfrom b import x_async\nx = 1\n", 2, "x"),
])
def test_a_name_beside_its_async_form_is_refused(source, line, name):
    said = f"^aio.py:{line}: the twin would merge '{name}_async' with '{name}'$"
    with pytest.raises(ValueError, match=said):
        write_twin(source, "aio.py")


@pytest.mark.parametrize("source", [
    "async def fetch_async(): ...\n",
    "from endpoint import paginate, paginate_async\npaginate(1)\n",
    "from endpoint import AsyncClient, Client\n",
    "class AsyncBooks: ...\nclass Books: ...\n",
    "def f():\n    x_async = 1\ndef g(x):\n    return x\n",
    "class C:\n    async def go_async(self): return self.go\n",
    "class C:\n    async def go_async(self, go): return go\n",
    "is_async = 1\ndef f(): ...\n",
])
def test_a_name_and_an_async_form_kept_apart_are_written(source):
    assert write_twin(source, "aio.py").startswith("# Generated from aio.py ")
