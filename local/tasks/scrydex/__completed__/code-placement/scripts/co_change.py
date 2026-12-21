#!/usr/bin/env python3
"""Which files change in the same commits, from `git log --name-only`.

Answers "do the parts change together?" with counts rather than taste, and
flags pairs that change together while living in different top-level
groups -- the sign that something is filed away from what it moves with.

Large restructure commits dominate any pair count, so commits touching more
than `--max-files` paths are dropped and reported separately. Read the
"usable history" line before trusting any pair: a thin or restructure-heavy
history is not evidence.

Usage
-----
    python co_change.py --src src --root scrydex \
        --features pokemon lorcana mtg gundam one_piece riftbound \
        --shared models lib config query utils errors

    python co_change.py --root scrydex --features ... --shared ... --max-files 15 --min-pair 4
    python co_change.py --root scrydex --features ... --shared ... --json

Exit codes: 0 clean, 1 a cross-group pair at or above --min-pair was found,
2 bad usage or git unavailable.
"""

from __future__ import annotations

import argparse
import itertools
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import PurePosixPath


def git_log(repo: str, paths: list[str], since: str | None) -> list[list[str]]:
    """Each commit as its list of touched paths, newest first."""
    cmd = ["git", "-C", repo, "log", "--name-only", "--no-merges", "--pretty=format:%H"]
    if since:
        cmd += [f"--since={since}"]
    if paths:
        cmd += ["--"] + paths
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"error: git log failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    commits: list[list[str]] = []
    current: list[str] | None = None
    for line in out.splitlines():
        if not line.strip():
            continue
        if len(line) == 40 and all(c in "0123456789abcdef" for c in line):
            current = []
            commits.append(current)
        elif current is not None:
            current.append(line)
    return commits


def group_of(path: str, root: str, features: set[str], shared: set[str]) -> str:
    """The top-level group a path belongs to, as `kind:name`."""
    parts = PurePosixPath(path).parts
    if root not in parts:
        return "other:outside"
    rest = parts[parts.index(root) + 1 :]
    if not rest:
        return "root:" + root
    top = PurePosixPath(rest[0]).stem if len(rest) == 1 else rest[0]
    if top in features:
        return "feature:" + top
    if top in shared:
        return "shared:" + top
    return "other:" + top


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--repo", default=".", help="repository root (default: .)")
    parser.add_argument("--src", default="src", help="path prefix to restrict the log to")
    parser.add_argument("--root", required=True, help="root package name, e.g. scrydex")
    parser.add_argument("--features", nargs="*", default=[], help="feature folder names")
    parser.add_argument("--shared", nargs="*", default=[], help="shared kind folder names")
    parser.add_argument("--since", help="a git --since date, to bound the history")
    parser.add_argument(
        "--max-files",
        type=int,
        default=15,
        help="drop commits touching more paths than this (default: 15)",
    )
    parser.add_argument(
        "--min-pair", type=int, default=4, help="report pairs seen at least this often (default: 4)"
    )
    parser.add_argument("--top", type=int, default=25, help="how many pairs to print (default: 25)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    features, shared = set(args.features), set(args.shared)
    paths = [args.src] if args.src else []
    commits = git_log(args.repo, paths, args.since)
    if not commits:
        print("error: no commits found for that path", file=sys.stderr)
        return 2

    suffix = ".py"
    kept: list[list[str]] = []
    dropped: list[int] = []
    for files in commits:
        code = [f for f in files if f.endswith(suffix)]
        if not code:
            continue
        if len(code) > args.max_files:
            dropped.append(len(code))
            continue
        kept.append(code)

    pairs: Counter[tuple[str, str]] = Counter()
    touches: Counter[str] = Counter()
    for files in kept:
        for path in set(files):
            touches[path] += 1
        for left, right in itertools.combinations(sorted(set(files)), 2):
            pairs[(left, right)] += 1

    group_pairs: Counter[tuple[str, str]] = Counter()
    cross: list[dict[str, object]] = []
    for (left, right), count in pairs.items():
        left_group = group_of(left, args.root, features, shared)
        right_group = group_of(right, args.root, features, shared)
        if left_group != right_group:
            group_pairs[tuple(sorted((left_group, right_group)))] += count
            if count >= args.min_pair:
                cross.append(
                    {
                        "a": left,
                        "b": right,
                        "a_group": left_group,
                        "b_group": right_group,
                        "commits": count,
                    }
                )
    cross.sort(key=lambda row: (-int(row["commits"]), str(row["a"])))

    within = sorted(
        (
            {"a": left, "b": right, "commits": count}
            for (left, right), count in pairs.items()
            if count >= args.min_pair
            and group_of(left, args.root, features, shared)
            == group_of(right, args.root, features, shared)
        ),
        key=lambda row: (-int(row["commits"]), str(row["a"])),
    )

    by_group: dict[str, int] = defaultdict(int)
    for path, count in touches.items():
        by_group[group_of(path, args.root, features, shared)] += count

    report = {
        "commits_touching_source": len(commits),
        "commits_used": len(kept),
        "commits_dropped_as_restructures": len(dropped),
        "largest_dropped_commit_files": max(dropped) if dropped else 0,
        "distinct_files": len(touches),
        "max_commits_touching_one_file": max(touches.values()) if touches else 0,
        "pairs_at_or_above_min": len(cross) + len(within),
        "cross_group_pairs": cross[: args.top],
        "within_group_pairs": within[: args.top],
        "group_pair_totals": {
            f"{a} + {b}": count for (a, b), count in group_pairs.most_common(args.top)
        },
        "touches_by_group": dict(sorted(by_group.items())),
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("usable history")
        print(f"  commits touching {args.src or 'the tree'}: {report['commits_touching_source']}")
        print(
            f"  used (<= {args.max_files} .py files): {report['commits_used']}; "
            f"dropped as restructures: {report['commits_dropped_as_restructures']} "
            f"(largest touched {report['largest_dropped_commit_files']} files)"
        )
        print(
            f"  distinct files: {report['distinct_files']}; "
            f"the most-touched file appears in {report['max_commits_touching_one_file']} used commits"
        )
        print(f"\ncross-group pairs seen >= {args.min_pair} times: {len(cross)}")
        for row in report["cross_group_pairs"]:
            print(f"  {row['commits']:>3}x  {row['a']}  +  {row['b']}")
            print(f"        {row['a_group']} / {row['b_group']}")
        print(f"\nwithin-group pairs seen >= {args.min_pair} times: {len(within)}")
        for row in report["within_group_pairs"]:
            print(f"  {row['commits']:>3}x  {row['a']}  +  {row['b']}")
        print("\ngroup-to-group co-change totals:")
        for key, count in report["group_pair_totals"].items():
            print(f"  {count:>5}  {key}")

    return 1 if cross else 0


if __name__ == "__main__":
    raise SystemExit(main())
