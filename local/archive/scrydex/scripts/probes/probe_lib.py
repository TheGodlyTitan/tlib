"""
Shared helpers for the API probe scripts.

The probes answer the open questions in docs/reference/usage.md by spending
a small, stated number of credits on purpose. They deliberately do not use
src/: they measure the API, not the SDK, and the SDK is not yet installable.

Measuring a credit cost is awkward because the usage endpoint lags by
thirty minutes or more. Reading it straight after a request tells you
nothing. So every cost probe runs in two phases:

    1. arm   Record a baseline, send a known number of requests, save state.
    2. read  Run later, after the lag, and compute the delta.

Between the two, do not make any other API request. Anything else that
spends credits lands in the same delta and makes the result meaningless.

GET /account/v1/usage costs no credit, so the baseline and the follow-up
read do not pollute the measurement.
"""

import argparse
import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv


load_dotenv()

BASE_URL = "https://api.scrydex.com"
USAGE_ENDPOINT = "/account/v1/usage"

RESULTS_DIR = Path(__file__).parent / "probe_results"

# The API documentation says usage data "may be delayed by 30 minutes or
# more". Observed on 2026-11-11, the usage endpoint had caught up fully
# within 7.7 minutes, and the dashboard sooner still. The default stays
# conservative; pass --lag to read earlier once you trust the shorter
# window, and re-read later if the delta looks short.
LAG_MINUTES = 15


def now() -> str:
    """Return an ISO timestamp, for the record kept in the state file."""
    return datetime.now(timezone.utc).isoformat()


def client() -> httpx.AsyncClient:
    """Return a client authenticated from the environment."""
    missing = [
        name
        for name in ("SCRYDEX_API_KEY", "SCRYDEX_TEAM_ID")
        if not os.environ.get(name)
    ]

    if missing:
        raise SystemExit(
            f"Missing environment variable(s): {', '.join(missing)}. "
            f"Copy .env.example to .env and fill them in."
        )

    return httpx.AsyncClient(
        base_url=BASE_URL,
        headers={
            "X-Api-Key": os.environ["SCRYDEX_API_KEY"],
            "X-Team-ID": os.environ["SCRYDEX_TEAM_ID"],
            "Accept": "application/json",
        },
        timeout=30.0,
    )


async def read_usage(http: httpx.AsyncClient) -> dict:
    """
    Return the account usage block. Costs no credit.

    Raises on anything other than 200, because a probe that cannot read
    usage cannot measure anything, and the failure itself is worth seeing.
    """
    response = await http.get(USAGE_ENDPOINT)
    response.raise_for_status()

    return response.json()["data"]


def describe_usage(usage: dict) -> str:
    """Return a one-line summary of a usage block."""
    return (
        f"consumed={usage['total_credits_consumed']} "
        f"remaining={usage['credits_remaining']} "
        f"overage={usage['overage_credits_consumed']} "
        f"period={usage['period_start'][:10]} to {usage['period_end'][:10]}"
    )


def record_response(response: httpx.Response) -> dict:
    """
    Capture everything about a response that a probe might need.

    The body is kept as text as well as parsed, because a rejection may not
    be JSON and the exact wording is part of what the probes are looking
    for.
    """
    try:
        parsed = response.json()
    except ValueError:
        parsed = None

    return {
        "status": response.status_code,
        "reason": response.reason_phrase,
        "url": str(response.url),
        "headers": dict(response.headers),
        "body_text": response.text,
        "body": parsed,
    }


def save_state(name: str, state: dict) -> Path:
    """Write a probe state file and return its path."""
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"{name}.json"
    path.write_text(json.dumps(state, indent=4), encoding="utf-8")

    return path


def load_state(name: str) -> dict:
    """Read a probe state file, or exit with instructions if it is absent."""
    path = RESULTS_DIR / f"{name}.json"

    if not path.exists():
        raise SystemExit(
            f"No armed probe found at {path}.\n"
            f"Run the arm phase first."
        )

    return json.loads(path.read_text(encoding="utf-8"))


def elapsed_minutes(state: dict) -> float:
    """Return how long ago the probe was armed, in minutes."""
    armed = datetime.fromisoformat(state["armed_at"])

    return (datetime.now(timezone.utc) - armed).total_seconds() / 60


def check_period(before: dict, after: dict) -> None:
    """
    Abort if the billing period rolled over mid-probe.

    The delta is a difference of two period-relative counters, so a reset
    between arming and reading makes it meaningless, and usually negative.
    """
    if before["period_start"] != after["period_start"]:
        raise SystemExit(
            f"The billing period rolled over during this probe "
            f"({before['period_start'][:10]} to "
            f"{after['period_start'][:10]}). The consumption counter reset, "
            f"so the delta is void. Re-run the probe inside one period."
        )


def confirm(
    cost: int,
    what: str,
    assume_yes: bool,
    quiet_window: bool = False,
) -> None:
    """
    State the cost and require a typed confirmation.

    Every probe spends real credits, so none of them proceeds on an
    accidental invocation.

    `quiet_window` adds the warning that matters most to a cost
    measurement: because the usage endpoint lags, requests made shortly
    BEFORE arming are not in the baseline and will still land in the delta.
    The quiet window runs either side of the probe, not only after it.
    """
    print(f"\nThis will send: {what}")
    print(f"Maximum credit cost: {cost}")

    if quiet_window:
        print(
            f"\nThis measures a credit delta. Confirm that no API request "
            f"has been made from any process in the last {LAG_MINUTES} "
            f"minutes: anything that recent is missing from the baseline "
            f"and will be counted against this probe."
        )

    if assume_yes:
        print("Proceeding (--yes).")
        return

    if input('Type "yes" to proceed: ').strip() != "yes":
        raise SystemExit("Aborted. Nothing was sent.")


def parser(description: str, phases: tuple[str, ...]) -> argparse.ArgumentParser:
    """Build the argument parser shared by the probes."""
    arg_parser = argparse.ArgumentParser(
        description=description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    arg_parser.add_argument("phase", choices=phases)
    arg_parser.add_argument(
        "--yes",
        action="store_true",
        help="skip the typed confirmation",
    )
    arg_parser.add_argument(
        "--lag",
        type=int,
        default=LAG_MINUTES,
        help=(
            f"minutes to require between arm and read "
            f"(default {LAG_MINUTES}; observed need is under 10)"
        ),
    )

    return arg_parser


def run(main) -> None:
    """Run a probe coroutine."""
    asyncio.run(main())
