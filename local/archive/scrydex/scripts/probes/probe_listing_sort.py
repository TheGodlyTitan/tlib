"""
Probe: does ``orderBy`` work on ``cards/{id}/listings``, and under what
field names?

Answers the open question `ListingSort.order_by` and
docs/_reference/api-endpoints.md both record as unconfirmed. It matters
more than most unconfirmed things here, because an ``orderBy`` the API does
not understand is *ignored rather than rejected* and the page is served at
full cost -- so a wrong value is not an error a caller sees, it is a
snapshot that silently claims an order it does not hold.

Sends one unsorted request as a control, then one per candidate
``orderBy``, and reports for each whether the order it came back in differs
from the control and whether it is actually sorted by the field asked for.

    python scripts/probes/probe_listing_sort.py --card base1-4

Interpreting the output, per candidate:

    sorted          the parameter works, and that spelling is the one.
    same as control the parameter was ignored. Try the other spelling.
    reordered       the parameter did something, but not what was asked.
                    Record the body and look at it.

One phase and no credit delta to wait for: the question is about the
response shape, not the cost, and the costs are already recorded in
usage.md. Seven requests, so seven credits.
"""

import local.archive.scrydex.scripts.probes.probe_lib as lib


NAME = "listing_sort"

# What the SDK assumes, plus `created`, in case the API's own name for
# when a listing appeared is not the model's `sold_at`. The `-` prefix
# for descending is the convention the documented `orderBy` examples
# use; if every candidate comes back ignored, the prefix is the first
# thing to vary.
CANDIDATES = (
    "-sold_at",
    "sold_at",
    "price",
    "-price",
    "created",
    "-created",
)


def listings(body) -> list[dict] | None:
    """The records in a page, or `None` if the envelope is not what we think."""
    if not isinstance(body, dict):
        return None
    data = body.get("data")
    return data if isinstance(data, list) else None


def key_of(field: str):
    """A sort key reading the field a candidate names off one listing."""
    name = field.lstrip("-")

    def read(listing: dict):
        return listing.get(name)

    return read


def verdict(control: list[dict], got: list[dict], field: str) -> str:
    """What one candidate's page says about whether `orderBy` took."""
    ids = [row.get("id") for row in got]
    if ids == [row.get("id") for row in control]:
        return "same as control -- the parameter was ignored"

    name = field.lstrip("-")
    if any(row.get(name) is None for row in got):
        return f"reordered, but no '{name}' field to check it against"

    values = [key_of(field)(row) for row in got]
    wanted = sorted(values, reverse=field.startswith("-"))
    if values == wanted:
        return f"sorted by {name} {'desc' if field.startswith('-') else 'asc'}"
    return "reordered, but not by the field asked for"


async def main() -> None:
    path = f"/pokemon/v1/cards/{ARGS.card}/listings"
    size = ARGS.size

    lib.confirm(
        cost=1 + len(CANDIDATES),
        what=(
            f"one unsorted request for {path} (page_size={size}), then one "
            f"per candidate orderBy: {', '.join(CANDIDATES)}"
        ),
        assume_yes=ARGS.yes,
    )

    results = {}

    async with lib.client() as http:
        first = lib.record_response(
            await http.get(path, params={"page_size": size})
        )
        control = listings(first["body"])
        print(f"\ncontrol -> {first['status']}, {control and len(control)} result(s)")

        if first["status"] != 200:
            raise SystemExit(
                f"The unsorted request failed ({first['status']}). The "
                f"endpoint itself is unconfirmed -- record this in "
                f"api-endpoints.md and stop here."
            )
        if not control:
            raise SystemExit(
                f"No listings came back for {ARGS.card}. Pick a card that "
                f"sells, with --card, before spending the rest."
            )
        if len(control) < 2:
            raise SystemExit(
                "One listing cannot be in the wrong order. Pick a card "
                "with more of them."
            )

        for field in CANDIDATES:
            response = lib.record_response(
                await http.get(
                    path, params={"page_size": size, "orderBy": field}
                )
            )
            got = listings(response["body"])
            if response["status"] != 200 or got is None:
                answer = f"HTTP {response['status']} -- rejected, not ignored"
            else:
                answer = verdict(control, got, field)
            results[field] = answer
            print(f"orderBy={field:<10} -> {answer}")

    state = {
        "probe":      NAME,
        "armed_at":   lib.now(),
        "card_id":    ARGS.card,
        "page_size":  size,
        "control":    [row.get("id") for row in control],
        "candidates": results,
    }
    print(f"\nRecorded in {lib.save_state(NAME, state)}")
    print(
        "\nPut the winning spellings into `_ORDER_BY` in "
        "src/scrydex/pokemon/enums/listing_sort.py, and record the answer "
        "in docs/_reference/api-endpoints.md."
    )

    if all("ignored" in answer for answer in results.values()):
        print(
            "\nEvery candidate was ignored. The endpoint may not sort at "
            "all, in which case ListingSort cannot be honoured as written "
            "and the four members are a lie the snapshot table enforces a "
            "CHECK on. Raise it before shipping."
        )


if __name__ == "__main__":
    arg_parser = lib.parser(__doc__, ("run",))
    arg_parser.add_argument(
        "--card",
        default="base1-4",
        help="card whose listings to sort (default base1-4)",
    )
    arg_parser.add_argument(
        "--size",
        type=int,
        default=10,
        help="listings per page (default 10; the order is all that matters)",
    )
    ARGS = arg_parser.parse_args()

    lib.run(main)
