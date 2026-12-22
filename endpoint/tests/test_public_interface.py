"""Fails when the public interface changes without anyone meaning it to.

`public_interface.txt` lists every public name, its signature, and the public
members of each class. After an intended change, rewrite it from `endpoint/`
and review its diff:

    python tests/test_public_interface.py
"""
from __future__ import annotations
from inspect import isclass, isfunction, isroutine, signature
from pathlib import Path
import dataclasses
import re

import endpoint
import endpoint.testing


RECORD = Path(__file__).with_name("public_interface.txt")


def shape(value):
    """Return a callable's parameters, or nothing where Python has none."""
    try:
        written = str(signature(value))
    except (TypeError, ValueError):
        return ""
    # An address, or a class's own path, says nothing about the interface.
    written = re.sub(r"<(?:function|class|factory)[^<>]*(?:<[^<>]*>[^<>]*)*>",
                     "...", written)
    # A set has no order of its own, so Python versions print it differently.
    written = re.sub(
        r"frozenset\({([^}]*)}\)",
        lambda match: str(sorted(match[1].split(", "))), written,
    )
    return written.replace("'", "")


def describe(name, value):
    """Yield a line for one export, and one for each member it declares."""
    if not isclass(value):
        kind = "def" if isfunction(value) else type(value).__name__
        text = shape(value) if callable(value) else f" = {value!r}"
        yield f"{kind} {name}{text}"
        return

    bases = ", ".join(base.__name__ for base in value.__bases__)
    yield f"class {name}({bases}){shape(value)}"
    members = {
        member: declared
        for base in reversed(value.__mro__)
        if base.__module__.startswith("endpoint")
        for member, declared in vars(base).items()
        if not member.startswith("_")
    }
    if dataclasses.is_dataclass(value):
        members |= {field.name: None for field in dataclasses.fields(value)
                    if not field.name.startswith("_")}
    for member, declared in sorted(members.items()):
        inner = getattr(declared, "__func__", declared)
        text  = shape(inner) if isroutine(inner) else ""
        yield f"    {name}.{member}{text}"


def interface():
    """Return the whole public interface as text."""
    lines = [
        line for module in (endpoint, endpoint.testing)
        for name in sorted(module.__all__)
        for line in (
            describe(f"{module.__name__}.{name}", getattr(module, name))
        )
    ]
    return "\n".join(lines) + "\n"


def test_the_public_interface_is_the_recorded_one():
    recorded = RECORD.read_text(encoding="utf-8").splitlines()
    assert interface().splitlines() == recorded, __doc__


if __name__ == "__main__":
    RECORD.write_text(interface(), encoding="utf-8", newline="\n")
