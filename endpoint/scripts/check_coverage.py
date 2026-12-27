"""Fails when Endpoint's own tests cover too little of `src`.

Coverage has one limit for lines and branches together, which lets either
hide the other. Run this from `endpoint/`, after the tests:

    pytest tests --cov --cov-report=json
    python scripts/check_coverage.py coverage.json
"""
from __future__ import annotations
from fnmatch import fnmatch
from pathlib import Path
import json
import sys


LEAST = 95.0
"""The percentage of lines, and separately of branches, to cover."""

COMPLETE = (
    "auth/*",
    "cache/*",
    "retry/*",
    "engine/attempts.py",
    "engine/call.py",
    "engine/drivers.py",
    "engine/entries.py",
    "engine/exchange.py",
    "engine/hops.py",
    "engine/redirects.py",
    "engine/requests.py",
    "engine/runtime.py",
    "messages/headers.py",
    "messages/origins.py",
    "messages/request.py",
    "messages/segments.py",
    "transports/httpx.py",
    "transports/async_httpx.py",
    "transports/client_options.py",
    "transports/httpx_errors.py",
    "transports/httpx_messages.py",
    "transports/log_filter.py",
)
"""Modules handling credentials, origins, redirects, retries or caching.

Every line and branch of these is covered.
"""


def main(report: str) -> int:
    """Print what falls short, returning 1 if anything does."""
    data     = json.loads(Path(report).read_text(encoding="utf-8"))
    totals   = data["totals"]
    lines    = 100 * totals["covered_lines"] / totals["num_statements"]
    branches = 100 * totals["covered_branches"] / totals["num_branches"]
    print(f"lines {lines:.2f}%, branches {branches:.2f}%, at least {LEAST}%")

    files = {
        name.replace("\\", "/").partition("src/endpoint/")[2]: found
        for name, found in data["files"].items()
    }
    short = [] if min(lines, branches) >= LEAST else ["the package as a whole"]
    for pattern in COMPLETE:
        matched = [name for name in files if fnmatch(name, pattern)]
        if not matched:
            short.append(f"{pattern}, which matches no module")
        short += [
            f"{name}: lines {found['missing_lines']}, "
            f"branches {found['missing_branches']}"
            for name in matched if (found := files[name])["missing_lines"]
            or found["missing_branches"]
        ]
    for problem in short:
        print(f"not covered: {problem}")
    return bool(short)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
