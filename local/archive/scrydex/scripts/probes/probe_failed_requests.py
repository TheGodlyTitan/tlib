"""
Probe: do failed requests cost credits?

Answers the open question in docs/reference/usage.md that decides whether a
reservation is released or kept when a request fails, and whether a retry
budget has to be reserved up front.

Sends two batches of three requests that should not succeed, measures them
together, and decodes the delta against how many actually failed.

    python scripts/probe_failed_requests.py arm
    (wait for the usage endpoint to catch up)
    python scripts/probe_failed_requests.py read [--lag 10]

Interpreting the delta, where the read phase prints both figures:

    = successes   failures are free, and a reservation is released
    = requests    every request bills, failures included
    between       one kind bills and the other does not

ANSWERED, 2026-11-11: every request billed one credit, failures included.
Six requests produced a delta of six. Three were 404s and three
unexpectedly returned 100 results each, which also rules out per-result
pricing: per-result would have billed three hundred.

Two things that run differed from the plan, and the file records both:

  - A malformed query parameter does not fail. `page=not-a-number` was
    ignored and the full first page was served, at full cost. The second
    batch now uses an unknown path instead, which does return 404.
  - The usage endpoint had caught up within eight minutes, not thirty.

5xx responses and timeouts are still not covered. Neither can be provoked
on demand, and guessing at them is worse than leaving the question open.
"""

import local.archive.scrydex.scripts.probes.probe_lib as lib


NAME = "failed_requests"

MISSING_CARD = "/pokemon/v1/cards/probe-does-not-exist-00000"

# An invalid query parameter is ignored by the API, not rejected, so it
# returns 200 and a full page of results at full cost. An unknown path is
# the only 4xx that can be provoked without spending on a success.
UNKNOWN_PATH = "/pokemon/v1/probe-no-such-resource"

BATCH_SIZE = 3


async def arm() -> None:
    lib.confirm(
        cost=BATCH_SIZE * 2,
        what=(
            f"{BATCH_SIZE} requests for a card that does not exist, and "
            f"{BATCH_SIZE} requests for an unknown path"
        ),
        assume_yes=ARGS.yes,
        quiet_window=True,
    )

    async with lib.client() as http:
        baseline = await lib.read_usage(http)
        print(f"\nBaseline: {lib.describe_usage(baseline)}")

        not_found = []
        for _ in range(BATCH_SIZE):
            response = await http.get(MISSING_CARD)
            not_found.append(lib.record_response(response))
            print(f"  missing card    -> {response.status_code}")

        bad_request = []
        for _ in range(BATCH_SIZE):
            response = await http.get(UNKNOWN_PATH)
            bad_request.append(lib.record_response(response))
            print(f"  unknown path    -> {response.status_code}")

    # A request that unexpectedly succeeded spent a credit without
    # measuring a failure, so the read phase has to know about it.
    unexpected = [
        record["status"]
        for record in not_found + bad_request
        if record["status"] == 200
    ]

    state = {
        "probe": NAME,
        "armed_at": lib.now(),
        "baseline": baseline,
        "batches": {
            "not_found": not_found,
            "bad_request": bad_request,
        },
        "unexpected_successes": unexpected,
    }

    path = lib.save_state(NAME, state)

    print(f"\nArmed. State saved to {path}")

    if unexpected:
        print(
            f"\nWarning: {len(unexpected)} request(s) returned 200. Those "
            f"spent a credit as a success, so subtract them from the delta."
        )

    print(
        f"\nWait at least {lib.LAG_MINUTES} minutes, make no other API "
        f"requests, then run:\n"
        f"    python scripts/probe_failed_requests.py read"
    )


async def read() -> None:
    state = lib.load_state(NAME)
    waited = lib.elapsed_minutes(state)

    if waited < ARGS.lag:
        raise SystemExit(
            f"Only {waited:.0f} minutes since arming, and --lag is "
            f"{ARGS.lag}. Wait {ARGS.lag - waited:.0f} more minutes, or "
            f"pass a lower --lag if the dashboard already shows the spend."
        )

    async with lib.client() as http:
        after = await lib.read_usage(http)

    baseline = state["baseline"]
    lib.check_period(baseline, after)

    delta = (
        after["total_credits_consumed"]
        - baseline["total_credits_consumed"]
    )

    # The delta covers every request sent, not only the ones that failed.
    # A request that unexpectedly returned 200 still spent a credit, so the
    # decode has to account for successes before attributing the rest to
    # failures.
    records = [r for batch in state["batches"].values() for r in batch]
    counts = {
        name: sum(1 for r in batch if r["status"] != 200)
        for name, batch in state["batches"].items()
    }
    sent = len(records)
    succeeded = sum(1 for r in records if r["status"] == 200)
    failed = sent - succeeded

    print(f"Armed  {waited:.0f} minutes ago")
    print(f"Before {lib.describe_usage(baseline)}")
    print(f"After  {lib.describe_usage(after)}")
    print(f"\nRequests sent:    {sent}")
    print(f"  succeeded (200): {succeeded}")
    print(f"  failed:          {failed} {counts}")
    print(f"Credits consumed: {delta}")

    if delta == sent:
        verdict = (
            "Every request billed one credit, failures included. A "
            "reservation is kept on failure, and the whole retry budget "
            "must be reserved before the first attempt."
        )
    elif delta == succeeded:
        verdict = (
            "Only the successful requests billed. Failures are free, and a "
            "reservation is released when a request fails."
        )
    elif succeeded < delta < sent:
        verdict = (
            "Some failures bill and some do not. Re-run each batch on its "
            "own to find out which."
        )
    else:
        verdict = (
            f"Delta of {delta} fits neither {succeeded} successes nor "
            f"{sent} requests. Either the window was not quiet, or some "
            f"request costs more than one credit."
        )

    print(f"\nVerdict: {verdict}")

    state["read_at"] = lib.now()
    state["after"] = after
    state["delta"] = delta
    state["failed_as_expected"] = counts
    state["verdict"] = verdict

    print(f"Recorded in {lib.save_state(NAME, state)}")


async def main() -> None:
    await (arm() if ARGS.phase == "arm" else read())


if __name__ == "__main__":
    ARGS = lib.parser(__doc__, ("arm", "read")).parse_args()
    lib.run(main)
