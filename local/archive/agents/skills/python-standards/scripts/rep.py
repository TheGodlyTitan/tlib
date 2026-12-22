#!/usr/bin/env python3
"""Replace inclusive 1-based line ranges in a file from a stdin spec.

Usage: python -I rep.py FILE [--dry-run] [--allow-inline] < SPEC

Spec format, blocks in any order:

    @@ <start> <end>      replace lines start..end with the lines below
    <replacement lines, verbatim; none means delete the range>
    @@i <line>            insert the lines below after <line> (0 = top)
    <inserted lines>

A header may carry a trailing ``# ...`` comment, so ``ranges.py`` output
can be pasted in as-is. Trailing blank lines in a block are dropped; a
line holding only ``\\`` stands for a blank line that is kept. A line
starting ``\\@@`` stands for a literal line starting ``@@``.

All line numbers refer to the file as it is before any block applies.
Overlapping ranges, an insertion inside a replaced range, a range out
of bounds, and a header tagged ``INLINE`` (unless --allow-inline) are
refused and nothing is written.
"""

import argparse
import difflib
import pathlib
import re
import sys

HEADER = re.compile(r"@@ (\d+) (\d+)(\s+#\s*(.*))?")
INSERT = re.compile(r"@@i (\d+)(\s+#\s*(.*))?")


def parse_spec(text: str) -> list[dict]:
    """Return the spec's blocks, in the order written."""
    blocks: list[dict] = []
    cur = None
    for ln in text.split("\n"):
        m, mi = HEADER.fullmatch(ln), INSERT.fullmatch(ln)
        if m:
            cur = {"start": int(m.group(1)), "end": int(m.group(2)),
                   "insert": False, "tag": m.group(4) or "", "body": []}
            blocks.append(cur)
        elif mi:
            cur = {"start": int(mi.group(1)), "end": int(mi.group(1)),
                   "insert": True, "tag": mi.group(3) or "", "body": []}
            blocks.append(cur)
        elif ln.startswith("@@"):
            sys.exit(f"bad header: {ln!r}")
        elif cur is not None:
            cur["body"].append(ln)
        elif ln.strip():
            sys.exit(f"text before the first header: {ln!r}")
    for b in blocks:
        while b["body"] and b["body"][-1] == "":
            b["body"].pop()
        b["body"] = ["" if ln == "\\" else
                     ln[1:] if ln.startswith("\\@@") else ln
                     for ln in b["body"]]
    return blocks


def validate(blocks: list[dict], n_lines: int, allow_inline: bool) -> None:
    """Exit with a message if any block is out of bounds or conflicts."""
    if not blocks:
        sys.exit("spec holds no blocks; nothing written")
    for b in blocks:
        label = (f"@@i {b['start']}" if b["insert"]
                 else f"@@ {b['start']} {b['end']}")
        if b["tag"].startswith("INLINE") and not allow_inline:
            sys.exit(f"{label} is tagged INLINE and would replace code "
                     "on that line; rewrite the full line and pass "
                     "--allow-inline")
        if b["insert"]:
            if not 0 <= b["start"] <= n_lines:
                sys.exit(f"{label} out of bounds (file has {n_lines} "
                         "lines)")
        elif not 1 <= b["start"] <= b["end"] <= n_lines:
            sys.exit(f"{label} out of bounds (file has {n_lines} lines)")

    replaces = sorted((b for b in blocks if not b["insert"]),
                      key=lambda b: b["start"])
    for prev, nxt in zip(replaces, replaces[1:]):
        if nxt["start"] <= prev["end"]:
            sys.exit(f"ranges overlap: @@ {prev['start']} {prev['end']} "
                     f"and @@ {nxt['start']} {nxt['end']}")
    for ins in (b for b in blocks if b["insert"]):
        for r in replaces:
            if r["start"] <= ins["start"] < r["end"]:
                sys.exit(f"@@i {ins['start']} falls inside "
                         f"@@ {r['start']} {r['end']}")
        inserts_here = [b for b in blocks
                        if b["insert"] and b["start"] == ins["start"]]
        if len(inserts_here) > 1:
            sys.exit(f"more than one @@i {ins['start']}; merge them")


def apply(lines: list[str], blocks: list[dict]) -> list[str]:
    """Return `lines` with every block applied, bottom of the file first."""
    out = list(lines)

    # Index where each block lands. At a shared index the replacement
    # must go first, or it would overwrite the inserted lines.
    def key(b: dict) -> tuple[int, int]:
        pos = b["start"] if b["insert"] else b["start"] - 1
        return (-pos, 1 if b["insert"] else 0)

    for b in sorted(blocks, key=key):
        if b["insert"]:
            out[b["start"]:b["start"]] = b["body"]
        else:
            out[b["start"] - 1:b["end"]] = b["body"]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="\n".join(__doc__.splitlines()[2:]))
    parser.add_argument("file", type=pathlib.Path)
    parser.add_argument("--dry-run", action="store_true",
                        help="print a diff and write nothing")
    parser.add_argument("--allow-inline", action="store_true",
                        help="accept headers tagged INLINE")
    args = parser.parse_args()

    raw = args.file.read_bytes().decode("utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    ends_with_newline = raw.endswith(newline)
    body = raw[:-len(newline)] if ends_with_newline else raw
    lines = body.split(newline) if body else []

    blocks = parse_spec(sys.stdin.read())
    validate(blocks, len(lines), args.allow_inline)
    new = apply(lines, blocks)

    if args.dry_run:
        sys.stdout.writelines(difflib.unified_diff(
            [ln + "\n" for ln in lines], [ln + "\n" for ln in new],
            str(args.file), str(args.file)))
        return 0
    text = newline.join(new) + (newline if ends_with_newline else "")
    args.file.write_bytes(text.encode("utf-8"))
    print(f"{args.file}: {len(blocks)} block(s) applied")
    return 0


if __name__ == "__main__":
    sys.exit(main())