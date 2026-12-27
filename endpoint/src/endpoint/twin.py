"""Writes the blocking twin of a module of awaited declarations.

A method that calls other operations cannot both block and await, so an
SDK serving both modes needs two trees. This writes the second from the
first::

    python -m endpoint.twin aio.py client.py
    python -m endpoint.twin --check aio.py client.py

``--check`` writes nothing and exits 1 where the twin is out of date.

Notes
-----
The rewrite is textual. It drops ``async`` and ``await`` and removes the
``Async`` prefix from every name, docstrings included, so a name that
starts with ``Async`` for another reason does not survive it. What it
cannot rewrite, such as a call into `asyncio`, is refused, and so is a
string, parameter or field ending ``_async``, which may name something on
the wire. So are a string holding ``await``, ``async def``, ``async with``
or ``async for``, and any `bytes` the rewrite would change. So is a call
of the module's own ``aiter`` or ``anext``, which would become one of the
builtin, and a call of the builtin where the module binds the ``iter`` or
``next`` it would become. Either name used as a value, such as
``f = anext`` or ``(anext)(x)``, is refused whoever owns it, and so is
``builtins.anext``, by any name the module gives `builtins`.

A `builtins` module passed to a function's parameter or returned by one is
not followed, and nor is a name held in a string or a class pattern.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
from keyword import kwlist
import warnings
import symtable
import argparse
import ast
import re

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


__all__ = (
    "REWRITES",
    "BANNER",
    "write_twin",
    "main",
)


BANNER = "# Generated from {source} by endpoint.twin. Edit that file instead.\n"
"""The first line of every generated module."""

KEYWORDS = "|".join(kwlist)

SUFFIXED = re.compile(
    rf"\b(?!(?:{KEYWORDS})_async\b)\w+_async\b"
    r"|\bawait |\basync (?=def |with |for )",
)
"""Text the rewrite changes that may name something on the wire."""

AWAITABLE = (
    r"\b(?:\w+\.)*Awaitable\[((?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])+)\]", r"\1",
)
"""The one rewrite whose match has an end of its own, and may run on to it."""

REWRITES: tuple[tuple[str, str], ...] = (
    (rf"\b(?!(?:{KEYWORDS})_async\b)(\w+)_async\b", r"\1"),
    (r"\bAsync(?=[A-Z])",             ""),
    (r"\basync (?=def |with |for )",  ""),
    (r"\bawait ",                     ""),
    AWAITABLE,
    (r"\b__a(iter|next|enter|exit)__\b", r"__\1__"),
    (r"(?<![.\w])(?<!def )(?<!class )a(iter|next)\(", r"\1("),
    (r"\bStopAsyncIteration\b",       "StopIteration"),
    (r"\basynccontextmanager\b",      "contextmanager"),
)
"""Each pattern and what it becomes, applied in order.

A name such as ``is_async`` is left, since ``is`` is a keyword.
"""

BUILTINS = frozenset({"aiter", "anext", "aiter_async", "anext_async"})
"""Names whose bare call the rewrite makes a call of ``iter`` or ``next``."""

AWAITED_NODES = (
    ast.AsyncFunctionDef, ast.AsyncWith, ast.AsyncFor, ast.Await,
)
"""Syntax no blocking module has."""


def write_twin(source: str, name: str) -> str:
    """Return the blocking form of one awaited module's source.

    Parameters
    ----------
    name
        The source's file name, named in the banner.

    Raises
    ------
    `ValueError`
        If a string, parameter or field would be renamed, or a call of
        the module's own ``aiter`` or ``anext`` replaced, or a call of
        the builtin captured by its own ``iter`` or ``next``, or the
        result is not valid Python, or still awaits something or uses
        `asyncio`, or ``aiter`` or ``anext`` as a value or from
        `builtins`, naming each line.
    """
    refuse(changed_text(source, name))
    before = rewritten(source, [each for each in REWRITES if each != AWAITABLE])
    source = rewritten(source)
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ValueError(
            f"{name}:{exc.lineno}: the twin is not valid Python: {exc.msg}",
        ) from exc
    nodes = list(ast.walk(tree))
    kept  = kept_builtins(nodes)
    left  = [
        f"{name}:{getattr(node, "lineno", 0)}: {found} has no blocking form"
        for node in nodes if (found := awaited_part(node) or kept.get(node))
    ]
    refuse(left)
    refuse(crossed_literals(before, tree, name))
    check_scopes(tree, name)
    return BANNER.format(source=name) + source


def check_scopes(tree: ast.Module, name: str) -> None:
    """Raise `ValueError` if a twin parses but does not compile.

    A name used before its ``global`` statement is only found then.
    """
    try:
        # What Python warns of here, it warns of in the source too.
        with warnings.catch_warnings(action="ignore"):
            compile(tree, name, "exec", dont_inherit=True)
    except SyntaxError as exc:
        raise ValueError(
            f"{name}:{exc.lineno}: the twin is not valid Python: {exc.msg}",
        ) from exc


def rewritten(
    source: str, rules: Iterable[tuple[str, str]] = REWRITES,
) -> str:
    """Return source with each of `rules` applied in order."""
    for pattern, replacement in rules:
        source = re.sub(pattern, replacement, source)
    return source


def crossed_literals(before: str, twin: ast.Module, name: str) -> list[str]:
    """Return each literal that an ``Awaitable[`` outside it has changed.

    One that opens in a literal or a comment may be closed by a bracket in
    another, and both then lose a part.

    Parameters
    ----------
    before
        The source with every rewrite applied but `AWAITABLE`.
    """
    # The two hold the same literals in the same order.
    pairs = zip(literals(ast.parse(before)), literals(twin))
    return [
        f"{name}:{node.lineno}: the twin would change {text}"
        for (node, text), (_, found) in pairs
        if found not in (text, re.sub(*AWAITABLE, text))
    ]


def literals(node: ast.AST) -> Iterator[tuple[ast.expr, str]]:
    """Yield each string and `bytes` in a tree, as it is written."""
    match node:
        case ast.Constant(value=str() | bytes()) | ast.JoinedStr():
            yield node, ast.unparse(node)
        case _:
            for part in ast.iter_child_nodes(node):
                yield from literals(part)


def refuse(found: list[str]) -> None:
    """Raise `ValueError` listing what was found, where anything was."""
    if found:
        raise ValueError("\n".join(found))


def changed_text(source: str, name: str) -> list[str]:
    """Return each parameter, field, string or call the twin would change.

    Text may name something on the wire. A docstring and ``__all__`` do not.
    A call counts where it is of the module's own ``aiter`` or ``anext``,
    or of the builtin where the twin would reach your ``iter`` or ``next``.
    """
    try:
        nodes = list(ast.walk(ast.parse(source)))
    except SyntaxError:
        return []
    bound = bound_names(nodes)
    return [
        *renamed_text(source, nodes, name),
        *spaced_names(source, nodes, name),
        *shadowed_calls(source, nodes, name, bound),
        *captured_calls(source, nodes, name, bound),
        *merged_names(source, nodes, name),
    ]


def merged_names(source: str, nodes: list[ast.AST], name: str) -> list[str]:
    """Return each name the twin would merge with its own shorter form.

    ``x_async`` becomes `x`, which is another name where a scope has both and
    binds either. Two that are only imported may be the two forms of one.
    """
    try:
        module = symtable.symtable(source, name, "exec")
    except SyntaxError:
        return []               # Compiling the twin reports it.
    scopes: list[symtable.SymbolTable] = [module]
    # By name: 0 where only used, 1 where imported, 2 where bound otherwise.
    shared: dict[str, int] = {}
    merged: set[str] = set()
    for scope in scopes:
        scopes += scope.get_children()
        held = shared if scope is module else {}
        for symbol in scope.get_symbols():
            text  = symbol.get_name()
            bound = 1 if symbol.is_imported() else 0
            if (symbol.is_assigned() or symbol.is_parameter()
                    or symbol.is_namespace()):
                bound = 2
            held.setdefault(text, 0)
            into = shared if symbol.is_global() else held
            into[text] = max(into.get(text, 0), bound)
        merged |= clashes(held)
    merged |= clashes(shared)
    places = {
        text: min(
            getattr(node, "lineno", 0) for node in nodes
            if text in (
                getattr(node, "id", None), getattr(node, "name", None),
                getattr(node, "arg", None), getattr(node, "asname", None),
            )
        )
        for text in merged
    }
    return [
        f"{name}:{line}: the twin would merge {text!r} with "
        f"{text.removesuffix("_async")!r}"
        for text, line in sorted(places.items(), key=lambda pair: pair[1])
    ]


def clashes(held: dict[str, int]) -> set[str]:
    """Return the names in one scope whose shorter form is another there."""
    found: set[str] = set()
    for text, bound in held.items():
        other = held.get(text.removesuffix("_async"))
        if other is None or not SUFFIXED.fullmatch(text):
            continue
        if (bound or other) and (bound, other) != (1, 1):
            found.add(text)
    return found


def renamed_text(source: str, nodes: list[ast.AST], name: str) -> list[str]:
    """Return each parameter, field or string the twin would change.

    A docstring and ``__all__`` are left out.
    """
    skipped: set[ast.AST] = set()
    for node in nodes:
        match node:
            case ast.Expr(value=bare):
                skipped.add(bare)
            case (
                ast.Assign(targets=[ast.Name(id="__all__")])
                | ast.AnnAssign(target=ast.Name(id="__all__"))
                | ast.AugAssign(target=ast.Name(id="__all__"))
            ):
                skipped.update(ast.walk(node))
    found: list[str] = []
    for node in nodes:
        match node:
            case (
                ast.arg(arg=text, lineno=line)
                | ast.keyword(arg=str(text), lineno=line)
                | ast.AnnAssign(target=ast.Name(id=text), lineno=line)
            ):
                pass
            case ast.Constant(value=str(text), lineno=line) if node not in skipped:
                pass
            case ast.Constant(value=bytes(raw), lineno=line) if node not in skipped:
                written = ast.get_source_segment(source, node) or ""
                try:
                    value = ast.literal_eval(f"({rewritten(written)})")
                except SyntaxError:
                    # Parsing the whole twin reports the original line number.
                    continue
                if value != raw:
                    found.append(f"{name}:{line}: the twin would rename {raw!r}")
                continue
            case _:
                continue
        if SUFFIXED.search(text):
            found.append(f"{name}:{line}: the twin would rename {text!r}")
    return found


def spaced_names(source: str, nodes: list[ast.AST], name: str) -> list[str]:
    """Return each attribute the twin would misread for a space at its dot.

    The rewrite of ``t . Awaitable[int]`` would leave ``t . int``, and that
    of ``queue. anext()`` a call of its `next`.
    """
    lines = source.encode().splitlines()
    found: list[str] = []
    for node in nodes:
        match node:
            case ast.Subscript(
                value=ast.Attribute(attr="Awaitable", lineno=line) as dotted,
            ):
                written = ast.get_source_segment(source, dotted) or ""
                if re.search(r"\s\.|\.\s", written):
                    found.append(
                        f"{name}:{line}: Awaitable after a space at its dot "
                        f"has no blocking form",
                    )
            case ast.Attribute(
                attr           = "aiter" | "anext" as called,
                end_lineno     = int(line),
                end_col_offset = int(end),
            ):
                after = lines[line - 1][end:]
                text  = ast.get_source_segment(source, node) or ""
                if after.startswith(b"(") and not text.endswith(f".{called}"):
                    found.append(
                        f"{name}:{line}: the twin would rename the method "
                        f"{called!r}",
                    )
    return found


def shadowed_calls(
    source: str, nodes: list[ast.AST], name: str, bound: frozenset[str],
) -> list[str]:
    """Return each call of the module's own ``aiter`` or ``anext``.

    A class body's own counts for a call in that body, which sees it.

    Parameters
    ----------
    bound
        What `bound_names` found in `nodes`.
    """
    own    = BUILTINS & bound
    bodies = [
        (BUILTINS & bound_names(list(ast.walk(ast.Module(node.body, [])))), node)
        for node in nodes if isinstance(node, ast.ClassDef)
    ]
    # Methods count here, unlike elsewhere, as nothing marks them as such.
    in_class = {
        part: local for local, node in bodies if local
        for item in node.body for part in class_scope(item)
    }
    found: list[str] = []
    for node in nodes:
        match node:
            case (
                ast.Call(func=ast.Name(id=text), lineno=line)
                | ast.MatchClass(cls=ast.Name(id=text), lineno=line)
            ) if text in own or text in in_class.get(node, ()):
                # The rewrite leaves `(anext)(x)` and `anext (x)` alone.
                called = ast.get_source_segment(source, node) or ""
                if called.startswith(f"{text}("):
                    found.append(
                        f"{name}:{line}: the twin would call the builtin, "
                        f"not your {text!r}",
                    )
    return found


def class_scope(node: ast.AST) -> Iterator[ast.AST]:
    """Yield the nodes of a class body's statement that see its names.

    What a function, a lambda, a comprehension or a nested class holds does
    not. Its decorators and defaults do, and what a comprehension is over.
    """
    yield node
    hidden: list[ast.AST] = []
    match node:
        case ast.FunctionDef(body=body) | ast.AsyncFunctionDef(body=body):
            hidden += body
        case ast.ClassDef(body=body):
            hidden += body
        case ast.Lambda(body=result):
            hidden.append(result)
        case (
            ast.ListComp() | ast.SetComp() | ast.DictComp() | ast.GeneratorExp()
        ):
            yield from class_scope(node.generators[0].iter)
            return
    for part in ast.iter_child_nodes(node):
        if part not in hidden:
            yield from class_scope(part)


def captured_calls(
    source: str, nodes: list[ast.AST], name: str, bound: frozenset[str],
) -> list[str]:
    """Return each builtin call the twin would make of a name bound here.

    Parameters
    ----------
    nodes
        The module's nodes, each after the one that holds it.
    bound
        What `bound_names` found in them.
    """
    # A class body also sees the names of its methods, as does all of a
    # method but its body: decorators, defaults, annotations, type parameters.
    in_class: dict[ast.AST, frozenset[str]] = {}
    for node in nodes:
        if isinstance(node, ast.ClassDef):
            local = bound_names(list(ast.walk(ast.Module(node.body, []))))
            for item in node.body:
                match item:
                    case ast.FunctionDef() | ast.AsyncFunctionDef():
                        parts = [
                            part for part in ast.iter_child_nodes(item)
                            if part not in item.body
                        ]
                    case _:
                        parts = [item]
                for part in parts:
                    in_class.update(dict.fromkeys(ast.walk(part), local))
    found: list[str] = []
    for node in nodes:
        match node:
            case ast.Call(
                func=ast.Name(id="aiter" | "anext" as called), lineno=line,
            ) if called not in (
                # One of your own is refused already.
                seen := bound | in_class.get(node, frozenset())
            ):
                mine = seen & {called[1:], f"{called[1:]}_async"}
                text = ast.get_source_segment(source, node) or ""
                if mine and text.startswith(f"{called}("):
                    found.append(
                        f"{name}:{line}: the twin would call your "
                        f"{min(mine)!r}, not the builtin",
                    )
    return found


def bound_names(nodes: list[ast.AST]) -> frozenset[str]:
    """Return the names a module binds itself, methods aside.

    A name counts wherever it is bound, with no regard to scope. One said to
    be ``global`` counts too, as a method of that name is then no method.

    Parameters
    ----------
    nodes
        The module's nodes, each after the one that holds it.
    """
    in_class: set[ast.AST] = set()
    skipped:  set[ast.AST] = set()
    bound:    set[object]  = set()
    for node in nodes:
        match node:
            case _ if node in skipped:
                continue
            case ast.ClassDef(body=body):
                in_class.update(body)
            case ast.FunctionDef() | ast.AsyncFunctionDef() if node in in_class:
                continue
            case ast.ImportFrom(module="builtins", level=0, names=names):
                skipped.update(
                    item for item in names if item.asname in (None, item.name)
                )
        if node in in_class:
            in_class.update(ast.iter_child_nodes(node))
        match node:
            case ast.alias(name=text, asname=other):
                bound.add(other or text.split(".")[0])
            case ast.Global(names=declared):
                bound.update(declared)
            case (
                ast.arg(arg=text)
                | ast.Name(id=text, ctx=ast.Store())
                | ast.MatchMapping(rest=str(text))
            ):
                bound.add(text)
            case _:
                # Functions, classes, type parameters, `except` and `case`.
                bound.add(getattr(node, "name", None))
    return frozenset(name for name in bound if isinstance(name, str))


def kept_builtins(nodes: list[ast.AST]) -> dict[ast.AST, str]:
    """Return each node of a twin that uses `aiter` or `anext`, and which.

    A bare name counts whoever owns it, and an attribute only on `builtins`
    or on a name the module gives it, with no regard to scope.
    """
    given   = [pair for node in nodes for pair in given_names(node)]
    modules = {"builtins", "__builtins__"}
    while more := {
        name for names, held in given if held & modules for name in names - modules
    }:
        modules |= more
    kept: dict[ast.AST, str] = {}
    for node in nodes:
        match node:
            case ast.Name(id="aiter" | "anext" as text, ctx=ast.Load()):
                kept[node] = text
            case ast.Attribute(value=owner, attr="aiter" | "anext" as text) if (
                held_names(owner) & modules
            ):
                kept[node] = text
            case ast.ImportFrom(module="builtins", level=0, names=names):
                kept.update(
                    (item, item.name) for item in names
                    if item.name in ("aiter", "anext")
                    and item.asname not in (None, item.name)
                )
    return kept


def given_names(node: ast.AST) -> list[tuple[set[str], set[str]]]:
    """Return each set of names a node binds, with the names in the value."""
    match node:
        case ast.alias(name=name, asname=str(other)):
            return [({other}, {name.split(".")[-1]})]
        case ast.Assign(targets=targets, value=value):
            held = held_names(value)
            return [(held_names(target), held) for target in targets]
        case (
            ast.AnnAssign(target=target, value=ast.expr() as value)
            | ast.NamedExpr(target=target, value=value)
            | ast.AugAssign(target=target, value=value)
            | ast.For(target=target, iter=value)
            | ast.comprehension(target=target, iter=value)
            | ast.withitem(optional_vars=ast.expr() as target, context_expr=value)
        ):
            return [(held_names(target), held_names(value))]
        case ast.Match(subject=subject, cases=cases):
            held = held_names(subject)
            caught: set[str] = set()
            for part in (part for case in cases for part in ast.walk(case.pattern)):
                match part:
                    case (
                        ast.MatchAs(name=str(name))
                        | ast.MatchStar(name=str(name))
                        | ast.MatchMapping(rest=str(name))
                    ):
                        caught.add(name)
                    case ast.MatchClass(kwd_attrs=attributes):
                        held.update(attributes)
            return [(caught, held)]
        case ast.arguments():
            placed = [*node.posonlyargs, *node.args]
            pairs  = [
                *zip(reversed(placed), reversed(node.defaults)),
                *zip(node.kwonlyargs, node.kw_defaults),
            ]
            return [({arg.arg}, held_names(value)) for arg, value in pairs if value]
    return []


def held_names(value: ast.AST) -> set[str]:
    """Return the names in an expression, only the last of a dotted one."""
    nodes  = list(ast.walk(value))
    owners = {node.value for node in nodes if isinstance(node, ast.Attribute)}
    names: set[str] = set()
    for node in nodes:
        match node:
            case ast.Name(id=text) | ast.Attribute(attr=text) if node not in owners:
                names.add(text)
    return names


def awaited_part(node: ast.AST) -> str | None:
    """Return what one node uses that only awaited code has, or `None`."""
    match node:
        case ast.Attribute(value=ast.Name(id="asyncio"), attr=attr):
            return f"asyncio.{attr}"
        case ast.ImportFrom(module=str(module), level=0) if (
            module.split(".")[0] == "asyncio"
        ):
            return "asyncio"
        case ast.alias(name=str(module), asname=str(other)) if (
            module.split(".")[0] == "asyncio" and other != module
        ):
            return "asyncio"
        case ast.Attribute(attr="aclose" | "aclosing" as attr):
            return attr
        case ast.alias(name="aclosing"):
            return "aclosing"
        case ast.Subscript(
            value=ast.Name(id="Awaitable") | ast.Attribute(attr="Awaitable"),
        ):
            return "Awaitable"
    return "async or await" if isinstance(node, AWAITED_NODES) else None


def main(argv: list[str] | None = None) -> int:
    """Write or check one twin, returning the exit code."""
    parser = argparse.ArgumentParser(prog="python -m endpoint.twin")
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--check", action="store_true")
    chosen = parser.parse_args(argv)

    if chosen.source.resolve() == chosen.target.resolve():
        parser.error("source and target are the same file")

    try:
        expected = write_twin(
            chosen.source.read_text(encoding="utf-8-sig"),
            chosen.source.name,
        )
    except ValueError as exc:
        print(exc)
        return 1
    if not chosen.check:
        chosen.target.write_text(expected, encoding="utf-8", newline="\n")
        return 0

    current = ""
    if chosen.target.exists():
        current = chosen.target.read_text(encoding="utf-8")
    if current == expected:
        return 0
    print(f"{chosen.target} is out of date with {chosen.source}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
