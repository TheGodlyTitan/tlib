"""
Probe: does a capped rejection consume a credit?

Answers the open question in docs/reference/usage.md that decides what the
SDK does after the first CreditCapError. If a refused request is free, the
SDK can keep failing harmlessly. If it bills, hitting the cap repeatedly is
expensive and the SDK must stop sending on the first one.

Three phases, because the baseline has to be recorded before the cap can
interfere with reading it, and the delta cannot be read until the usage
endpoint has caught up:

    python scripts/probe_capped_rejection_cost.py baseline   # cap off or on
    (set the account credit cap low, on the Scrydex website)
    python scripts/probe_capped_rejection_cost.py arm        # 3 refusals
    (clear the cap)
    (wait 45 minutes, making no other API requests)
    python scripts/probe_capped_rejection_cost.py read

Interpreting the delta:

    0   capped rejections are free. The SDK may fail repeatedly.
    3   each refusal bills a credit. The SDK must refuse locally after the
        first one rather than asking again.

Run probe_capped_response.py first. It establishes what a refusal looks
like, and its single request would otherwise land inside this measurement
window and distort the delta.
"""

import local.archive.scrydex.scripts.probes.probe_lib as lib


NAME = "capped_rejection_cost"

CHEAP_REQUEST = "/pokemon/v1/cards/sv1-1"
ATTEMPTS = 3


async def baseline() -> None:
    """
    Record the pre-cap usage figure.

    The cap may refuse the usage endpoint, so this is recorded separately
    rather than inside the arm phase. If the usage endpoint is readable
    under the cap, the cap can stay set throughout.
    """
    async with lib.client() as http:
        usage = await lib.read_usage(http)

    state = {
        "probe": NAME,
        "baseline_at": lib.now(),
        "baseline": usage,
    }

    print(f"Baseline: {lib.describe_usage(usage)}")
    print(f"Saved to {lib.save_state(NAME, state)}")
    print(
        f"\nNow set the account credit cap to "
        f"{usage['total_credits_consumed']} on the Scrydex website, then "
        f"run:\n"
        f"    python scripts/probe_capped_rejection_cost.py arm\n"
        f"\nMake no other API requests between now and the read phase. "
        f"Anything else that spends credits lands in the same delta."
    )


async def arm() -> None:
    state = lib.load_state(NAME)

    if "baseline" not in state:
        raise SystemExit(
            "No baseline recorded. Run the baseline phase before setting "
            "the cap."
        )

    lib.confirm(
        cost=ATTEMPTS,
        what=(
            f"{ATTEMPTS} requests for {CHEAP_REQUEST}, all expected to be "
            f"refused by the cap"
        ),
        assume_yes=ARGS.yes,
        quiet_window=True,
    )

    records = []

    async with lib.client() as http:
        for attempt in range(1, ATTEMPTS + 1):
            record = lib.record_response(await http.get(CHEAP_REQUEST))
            records.append(record)
            print(f"  attempt {attempt} -> {record['status']}")

            if record["status"] == 200:
                raise SystemExit(
                    "The request succeeded, so the cap is not in effect. "
                    "Nothing was measured. Set the cap lower, confirm with "
                    "probe_capped_response.py, then arm again.\n"
                    "Note that this attempt did spend a credit as a "
                    "success, so re-run the baseline phase first."
                )

    statuses = sorted({record["status"] for record in records})

    state["armed_at"] = lib.now()
    state["attempts"] = records
    state["statuses"] = statuses

    path = lib.save_state(NAME, state)

    print(f"\nAll {ATTEMPTS} refused with {statuses}. State saved to {path}")
    print(
        f"\nClear the account credit cap now, then wait at least "
        f"{lib.LAG_MINUTES} minutes and run:\n"
        f"    python scripts/probe_capped_rejection_cost.py read\n"
        f"\nThe read only touches the free usage endpoint, so clearing the "
        f"cap first costs nothing and avoids the cap refusing the read."
    )


async def read() -> None:
    state = lib.load_state(NAME)

    if "armed_at" not in state:
        raise SystemExit("Probe was never armed. Nothing to read.")

    waited = lib.elapsed_minutes(state)

    if waited < lib.LAG_MINUTES:
        raise SystemExit(
            f"Only {waited:.0f} minutes since arming. Wait "
            f"{lib.LAG_MINUTES - waited:.0f} more minutes."
        )

    async with lib.client() as http:
        after = await lib.read_usage(http)

    before = state["baseline"]
    lib.check_period(before, after)

    delta = (
        after["total_credits_consumed"]
        - before["total_credits_consumed"]
    )

    print(f"Armed  {waited:.0f} minutes ago")
    print(f"Before {lib.describe_usage(before)}")
    print(f"After  {lib.describe_usage(after)}")
    print(f"\nRefusals sent:    {ATTEMPTS} with status {state['statuses']}")
    print(f"Credits consumed: {delta}")

    if delta == 0:
        verdict = (
            "Capped rejections are free. Repeated attempts are harmless, "
            "though still pointless."
        )
    elif delta == ATTEMPTS:
        verdict = (
            "Each capped rejection costs a credit. The SDK must stop "
            "sending after the first CreditCapError."
        )
    else:
        verdict = (
            f"Unexpected delta of {delta} for {ATTEMPTS} refusals. Confirm "
            "nothing else spent credits in the window, then repeat."
        )

    print(f"\nVerdict: {verdict}")

    state["read_at"] = lib.now()
    state["after"] = after
    state["delta"] = delta
    state["verdict"] = verdict

    print(f"Recorded in {lib.save_state(NAME, state)}")


async def main() -> None:
    phases = {"baseline": baseline, "arm": arm, "read": read}

    await phases[ARGS.phase]()


if __name__ == "__main__":
    ARGS = lib.parser(__doc__, ("baseline", "arm", "read")).parse_args()
    lib.run(main)
