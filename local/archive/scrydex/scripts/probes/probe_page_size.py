"""
Probe: does page size affect credit cost?

Answers the open question in docs/reference/usage.md that decides the
capture budget. One credit per page and one credit per result differ by two
orders of magnitude over a full domain sweep, which is the difference
between a sweep and a bill.

Sends two collection requests, one asking for a single result and one
asking for several, then compares the credit delta against the number of
results actually returned.

    python scripts/probe_page_size.py arm [--size 25] [--param page_size]
    (wait 45 minutes, making no other API requests)
    python scripts/probe_page_size.py read

Interpreting the delta, where n is the number of results the large request
actually returned:

    2        cost is per request. Sweep with the largest page the API allows.
    1 + n    cost scales with results. Page size is irrelevant to the bill,
             and a full sweep costs one credit per card.
    other    neither model fits. Record the numbers and repeat.

The arm phase stops before the expensive request if the first one shows the
page-size parameter is being ignored, because a probe that cannot vary the
result count cannot answer anything. The pagination keys in the response
are recorded either way, since their names are themselves unconfirmed.
"""

import local.archive.scrydex.scripts.probes.probe_lib as lib


NAME = "page_size"

COLLECTION = "/pokemon/v1/cards"


def count_results(body) -> int | None:
    """
    Return the number of records in a response, or None if the shape is
    not what was expected.

    The envelope is assumed to be {"data": [...]}, as it is for the usage
    endpoint. If it is not, the probe says so rather than guessing.
    """
    if not isinstance(body, dict):
        return None

    data = body.get("data")

    return len(data) if isinstance(data, list) else None


def envelope_keys(body) -> list[str]:
    """Return the non-data top-level keys, which carry pagination metadata."""
    if not isinstance(body, dict):
        return []

    return sorted(key for key in body if key != "data")


async def arm() -> None:
    param = ARGS.param
    size = ARGS.size

    lib.confirm(
        cost=1 + size,
        what=(
            f"one request for {COLLECTION} with {param}=1, then one with "
            f"{param}={size}"
        ),
        assume_yes=ARGS.yes,
        quiet_window=True,
    )

    async with lib.client() as http:
        baseline = await lib.read_usage(http)
        print(f"\nBaseline: {lib.describe_usage(baseline)}")

        small = lib.record_response(
            await http.get(COLLECTION, params={param: 1})
        )
        small_count = count_results(small["body"])
        print(
            f"  {param}=1 -> {small['status']}, "
            f"{small_count} result(s), keys {envelope_keys(small['body'])}"
        )

        if small["status"] != 200:
            raise SystemExit(
                f"The first request failed ({small['status']}). Fix the "
                f"endpoint or the parameter name before spending more."
            )

        if small_count is None:
            raise SystemExit(
                "Could not find a list of records in the response. Inspect "
                "the body and adjust count_results() for the real envelope."
            )

        if small_count != 1:
            raise SystemExit(
                f"Asked for 1 result and received {small_count}. The "
                f'"{param}" parameter is being ignored or is named '
                f"differently, so result count cannot be varied and the "
                f"probe cannot answer anything. Re-run with --param once "
                f"the real name is known. Keys seen: "
                f"{envelope_keys(small['body'])}"
            )

        large = lib.record_response(
            await http.get(COLLECTION, params={param: size})
        )
        large_count = count_results(large["body"])
        print(f"  {param}={size} -> {large['status']}, {large_count} result(s)")

    if large_count not in (None, size):
        print(
            f"\nNote: asked for {size} and received {large_count}. The API "
            f"caps the page size. The verdict uses what was returned, not "
            f"what was asked for."
        )

    state = {
        "probe": NAME,
        "armed_at": lib.now(),
        "baseline": baseline,
        "param": param,
        "requested": {"small": 1, "large": size},
        "returned": {"small": small_count, "large": large_count},
        "envelope_keys": envelope_keys(large["body"]),
        "responses": {
            "small": {k: v for k, v in small.items() if k != "body"},
            "large": {k: v for k, v in large.items() if k != "body"},
        },
    }

    path = lib.save_state(NAME, state)

    print(f"\nArmed. State saved to {path}")
    print(
        f"\nWait at least {lib.LAG_MINUTES} minutes, make no other API "
        f"requests, then run:\n"
        f"    python scripts/probe_page_size.py read"
    )


async def read() -> None:
    state = lib.load_state(NAME)
    waited = lib.elapsed_minutes(state)

    if waited < lib.LAG_MINUTES:
        raise SystemExit(
            f"Only {waited:.0f} minutes since arming. Wait "
            f"{lib.LAG_MINUTES - waited:.0f} more minutes."
        )

    async with lib.client() as http:
        after = await lib.read_usage(http)

    baseline = state["baseline"]
    lib.check_period(baseline, after)

    delta = (
        after["total_credits_consumed"]
        - baseline["total_credits_consumed"]
    )

    returned = state["returned"]["large"] or 0
    per_result = 1 + returned

    print(f"Armed  {waited:.0f} minutes ago")
    print(f"Before {lib.describe_usage(baseline)}")
    print(f"After  {lib.describe_usage(after)}")
    print(
        f"\nResults returned: 1 and {returned}\n"
        f"Credits consumed: {delta}\n"
        f"Per-request would be 2, per-result would be {per_result}"
    )

    if delta == 2:
        verdict = (
            "Cost is per request. Sweep with the largest page the API "
            "allows."
        )
    elif delta == per_result:
        verdict = (
            "Cost scales with results. Page size does not change the bill, "
            "so a full sweep costs one credit per record."
        )
    else:
        verdict = (
            "Neither model fits. Check that nothing else spent credits "
            "during the window, then repeat."
        )

    print(f"\nVerdict: {verdict}")

    state["read_at"] = lib.now()
    state["after"] = after
    state["delta"] = delta
    state["verdict"] = verdict

    print(f"Recorded in {lib.save_state(NAME, state)}")


async def main() -> None:
    await (arm() if ARGS.phase == "arm" else read())


if __name__ == "__main__":
    arg_parser = lib.parser(__doc__, ("arm", "read"))
    arg_parser.add_argument(
        "--size",
        type=int,
        default=25,
        help="results to ask for in the large request (default 25)",
    )
    arg_parser.add_argument(
        "--param",
        default="page_size",
        help="page size parameter name (default page_size)",
    )
    ARGS = arg_parser.parse_args()

    lib.run(main)
