"""
Probe: what does a capped request return?

Answers the open question in docs/reference/usage.md that decides how the
transport recognises an account credit cap. The SDK has to tell a capped
rejection apart from a rate limit and from an authorisation failure,
because a rate limit is retried and a cap must never be.

This probe needs the account credit cap set deliberately low, on the
Scrydex website, so the next request is refused. It then sends one cheap
request and records the status, the headers and the body verbatim.

    python scripts/probe_capped_response.py plan     # what cap to set
    python scripts/probe_capped_response.py run      # send one request

No waiting is needed. This probe is about the shape of the rejection, not
about credits. Whether that rejection costs a credit is a separate
question, measured by probe_capped_rejection_cost.py, which wants the cap
left in place.

Afterwards, clear the cap. A cap left set will refuse everything, including
the next capture run, and it is easy to forget.
"""

import local.archive.scrydex.scripts.probes.probe_lib as lib


NAME = "capped_response"

CHEAP_REQUEST = "/pokemon/v1/cards/sv1-1"


async def plan() -> None:
    """Report the cap value to set, without sending anything billable."""
    async with lib.client() as http:
        usage = await lib.read_usage(http)

    consumed = usage["total_credits_consumed"]

    print(f"Current usage: {lib.describe_usage(usage)}")
    print(
        f"\nOn the Scrydex website, set the account credit cap to "
        f"{consumed}.\n"
        f"\nThat figure is the consumption the API is reporting now, and it "
        f"lags by thirty minutes or more, so your true consumption is at "
        f"least that high. A cap at {consumed} should therefore refuse the "
        f"very next request.\n"
        f"\nThen run:\n"
        f"    python scripts/probe_capped_response.py run\n"
        f"\nRemember to clear the cap when both cap probes are done. Blank "
        f'means "no cap", per the documentation.'
    )


async def run() -> None:
    lib.confirm(
        cost=1,
        what=f"one request for {CHEAP_REQUEST}, expected to be refused",
        assume_yes=ARGS.yes,
    )

    async with lib.client() as http:
        # Read usage first. If the cap refuses even the free usage
        # endpoint, that is itself a finding worth recording.
        try:
            usage = await lib.read_usage(http)
            usage_readable = True
            print(f"\nUsage endpoint still readable: {lib.describe_usage(usage)}")
        except Exception as exc:
            usage = None
            usage_readable = False
            print(f"\nUsage endpoint refused under the cap: {exc!r}")

        record = lib.record_response(await http.get(CHEAP_REQUEST))

    print(f"\nStatus:  {record['status']} {record['reason']}")
    print(f"URL:     {record['url']}")
    print("\nHeaders:")
    for key, value in record["headers"].items():
        print(f"    {key}: {value}")
    print(f"\nBody:\n{record['body_text']}")

    if record["status"] == 200:
        print(
            "\nThe request succeeded, so the cap is not in effect. Either "
            "it was not saved, it is above your true consumption, or it "
            "takes time to apply. Set it lower and run this again."
        )
    else:
        print(
            f"\nThe cap refused the request with {record['status']}. Map "
            f"this to CreditCapError in the transport, and match on "
            f"something in the body or headers above rather than on the "
            f"status alone, since {record['status']} is also used for "
            f"other failures."
        )

    state = {
        "probe": NAME,
        "armed_at": lib.now(),
        "usage_endpoint_readable_under_cap": usage_readable,
        "usage": usage,
        "response": record,
    }

    print(f"\nRecorded in {lib.save_state(NAME, state)}")
    print(
        "\nLeave the cap in place if you intend to run "
        "probe_capped_rejection_cost.py next. Otherwise clear it now."
    )


async def main() -> None:
    await (plan() if ARGS.phase == "plan" else run())


if __name__ == "__main__":
    ARGS = lib.parser(__doc__, ("plan", "run")).parse_args()
    lib.run(main)
