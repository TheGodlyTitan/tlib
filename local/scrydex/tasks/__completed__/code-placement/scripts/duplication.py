#!/usr/bin/env python3
"""Names defined in more than one place, and enums with the same members.

Collects every top-level class, function and enum from a package with `ast`
and reports:

  * names defined in two or more modules, with the groups they sit in
  * enum classes whose member sets are identical or near-identical, which is
    the signal that one definition is being copied per feature
  * single-member and empty enums, which are placeholders rather than
    vocabularies

A name repeated across feature folders is not automatically wrong -- two
games may own genuinely different vocabularies under one word. Identical
member sets are what makes it a duplicate.

Usage
-----
    python duplication.py --src src --root scrydex \
        --features pokemon lorcana mtg gundam one_piece riftbound \
        --shared models lib config query utils errors

    python duplication.py --src src --root scrydex --features ... --similar 0.8 --json

Exit codes: 0 clean, 1 an identical enum member set was found in more than
one place, 2 bad usage.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import defaultdict
from pathlib import Path


def module_name(path: Path, src: Path) -> str:
    """Dotted module name for a file, relative to the source root."""
    rel = path.relative_to(src).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def group_of(name: str, root: str, features: set[str], shared: set[str]) -> str:
    """The top-level group a module belongs to, as `kind:name`."""
    rest = name[len(root) + 1 :] if name.startswith(root + ".") else ""
    if not rest:
        return "root:" + root
    top = rest.split(".")[0]
    if top in features:
        return "feature:" + top
    if top in shared:
        return "shared:" + top
    return "other:" + top


def enum_members(node: ast.ClassDef) -> list[str] | None:
    """Assigned member values of a class, or None when it assigns none.

    A member is an `ALL_CAPS = "value"` assignment, per PEP 8's convention
    for enum members. The base-class name is not consulted, so a project's
    own enum base is picked up without being configured, and a class with a
    lowercase string attribute (`path = "listings"`) is not mistaken for a
    vocabulary. Methods are allowed: enums carry them.
    """
    values: list[str] = []
    for statement in node.body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target = statement.targets[0]
            if (
                isinstance(target, ast.Name)
                and target.id.isupper()
                and not target.id.startswith("__")
                and isinstance(statement.value, ast.Constant)
                and isinstance(statement.value.value, str)
            ):
                values.append(f"{target.id}={statement.value.value}")
    return values or None


def jaccard(left: set[str], right: set[str]) -> float:
    """Overlap of two member sets, 0.0 to 1.0."""
    union = left | right
    return len(left & right) / len(union) if union else 1.0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--src", default="src", help="source root holding the package")
    parser.add_argument("--root", required=True, help="root package name, e.g. scrydex")
    parser.add_argument("--features", nargs="*", default=[], help="feature folder names")
    parser.add_argument("--shared", nargs="*", default=[], help="shared kind folder names")
    parser.add_argument(
        "--similar",
        type=float,
        default=0.8,
        help="report enum pairs overlapping at least this much (default: 0.8)",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    src = Path(args.src)
    package = src / Path(*args.root.split("."))
    if not package.is_dir():
        print(f"error: no such package: {package}", file=sys.stderr)
        return 2
    features, shared = set(args.features), set(args.shared)

    definitions: dict[str, list[dict[str, object]]] = defaultdict(list)
    enums: list[dict[str, object]] = []
    for path in sorted(package.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        module = module_name(path, src)
        group = group_of(module, args.root, features, shared)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                kind = "class" if isinstance(node, ast.ClassDef) else "function"
                members = enum_members(node) if isinstance(node, ast.ClassDef) else None
                if members is not None:
                    kind = "enum"
                    enums.append(
                        {
                            "name": node.name,
                            "module": module,
                            "group": group,
                            "file": str(path.as_posix()),
                            "line": node.lineno,
                            "members": members,
                        }
                    )
                definitions[node.name].append(
                    {
                        "kind": kind,
                        "module": module,
                        "group": group,
                        "file": str(path.as_posix()),
                        "line": node.lineno,
                        "members": len(members) if members else None,
                    }
                )

    repeated = {
        name: sorted(sites, key=lambda site: str(site["module"]))
        for name, sites in sorted(definitions.items())
        if len({site["module"] for site in sites}) > 1
    }

    identical: list[dict[str, object]] = []
    similar: list[dict[str, object]] = []
    subsets: list[dict[str, object]] = []
    for index, left in enumerate(enums):
        for right in enums[index + 1 :]:
            left_set, right_set = set(left["members"]), set(right["members"])  # type: ignore[arg-type]
            score = jaccard(left_set, right_set)
            row = {
                "a": f"{left['module']}.{left['name']}",
                "b": f"{right['module']}.{right['name']}",
                "a_at": f"{left['file']}:{left['line']}",
                "b_at": f"{right['file']}:{right['line']}",
                "a_group": left["group"],
                "b_group": right["group"],
                "members": len(left_set),
                "overlap": round(score, 3),
            }
            if score == 1.0:
                identical.append(row)
            elif score >= args.similar:
                similar.append(row)
            elif left["name"] == right["name"] and (
                left_set < right_set or right_set < left_set
            ):
                # One vocabulary is a strict narrowing of the other: the same
                # concept defined twice, not two different concepts.
                narrow, wide = (left, right) if left_set < right_set else (right, left)
                subsets.append(
                    {
                        "narrow": f"{narrow['module']}.{narrow['name']}",
                        "narrow_at": f"{narrow['file']}:{narrow['line']}",
                        "narrow_members": len(narrow["members"]),  # type: ignore[arg-type]
                        "wide": f"{wide['module']}.{wide['name']}",
                        "wide_at": f"{wide['file']}:{wide['line']}",
                        "wide_members": len(wide["members"]),  # type: ignore[arg-type]
                    }
                )
    similar.sort(key=lambda row: -float(row["overlap"]))
    subsets.sort(key=lambda row: str(row["narrow"]))

    placeholders = sorted(
        (
            {
                "name": f"{entry['module']}.{entry['name']}",
                "at": f"{entry['file']}:{entry['line']}",
                "members": len(entry["members"]),  # type: ignore[arg-type]
            }
            for entry in enums
            if len(entry["members"]) <= 1  # type: ignore[arg-type]
        ),
        key=lambda row: str(row["name"]),
    )

    report = {
        "modules_scanned": len({entry["module"] for entry in enums}) or None,
        "enums_found": len(enums),
        "repeated_names": repeated,
        "identical_enum_pairs": identical,
        "similar_enum_pairs": similar,
        "subset_enum_pairs": subsets,
        "placeholder_enums": placeholders,
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"{len(enums)} enum classes found\n")
        print(f"names defined in more than one module: {len(repeated)}")
        for name, sites in repeated.items():
            groups = sorted({str(site["group"]) for site in sites})
            print(f"  {name}  ({len(sites)} definitions across {len(groups)} groups)")
            for site in sites:
                size = f", {site['members']} members" if site["members"] else ""
                print(f"      {site['file']}:{site['line']}  [{site['group']}{size}]")
        print(f"\nenums with identical member sets: {len(identical)}")
        for row in identical:
            print(f"  {row['members']} members  {row['a']}  ==  {row['b']}")
            print(f"      {row['a_at']}  /  {row['b_at']}")
        print(f"\nenums overlapping >= {args.similar}: {len(similar)}")
        for row in similar:
            print(f"  {row['overlap']}  {row['a']}  ~  {row['b']}")
        print(f"\nsame name, one member set strictly inside the other: {len(subsets)}")
        for row in subsets:
            print(f"  {row['narrow']} ({row['narrow_members']}) < {row['wide']} ({row['wide_members']})")
            print(f"      {row['narrow_at']}  /  {row['wide_at']}")
        print(f"\nplaceholder enums (0 or 1 member): {len(placeholders)}")
        for row in placeholders:
            print(f"  {row['members']}  {row['name']}  ({row['at']})")

    return 1 if identical else 0


if __name__ == "__main__":
    raise SystemExit(main())
