"""
Probe: which boolean form of ``q`` does the API serve, and how does it
fold text?

The sibling of probe_card_search.py, which measured the grouped form
``field:(a OR b)`` at **HTTP 500** and the exact negation
``-!field:value`` at **HTTP 400** on 2026-11-28. What it did *not*
separate is whether the 500 was the parentheses or the ``OR`` -- and that
one unknown is why four capabilities are currently refused rather than
sent: ``any_of``, ``none_of``, ``|`` and ``~`` all render a parenthesised
group, and every refusal bills.

It also asks the one question that governs how much a search can be
answered for free. ``local=None`` routes to the database only where a
term's two renderings ask the same question, and every loose text term is
excluded from that because ``LIKE`` folds case for ASCII only and the
API's own folding has never been measured. Measuring it is what would
widen the stability table to text -- which is most of what a caller
searches by. See the "Choosing the source" section of
docs/_reference/queries.md.

    python scripts/probes/probe_query_forms.py run

One control and seven questions, one request each, so eight credits --
fewer if an early question is refused, since the ladder stops there. One
phase and no credit delta to wait for: the questions are about the
response, not the cost, and the costs are already recorded in usage.md.

Interpreting each answer, as probe_card_search.py set out:

    filtered    total_count fell below the control. The form works.
    ignored     total_count equals the control. The form was ignored, and
                the page was billed for nothing.
    rejected    a non-200. Better than ignored: it costs a credit and
                says so.

The two folding questions read differently, because neither answer is a
refusal. They are read as a **pair**: ``folded_lower`` against
``folded_exact`` says whether case matters, and ``accent_plain`` against
``accent_marked`` says whether an accent does. Equal counts mean the API
folds; different counts mean it does not.

What each answer changes:

    bare_or filtered      -> the 500 was the parentheses, not the `OR`.
                             Render `any_of` as `field:a OR field:b` and
                             `|` without its parentheses, and all four
                             forms come back.
    grouped_or filtered   -> the earlier 500 was something else in that
                             query. Restore `|` and `~` as they were.
    both rejected         -> the API has no OR. The four stay local-only,
                             and queries.md records it as measured rather
                             than inferred.
    bare_negation         -> confirms the API's own documented `-field:v`
                             works, which localises the earlier 400 to the
                             `!` marker rather than to negation itself.
    folding equal         -> loose text terms become mode-stable, and
                             `local=None` can answer most searches for
                             free. Add them to `_MODE_STABLE` in
                             src/scrydex/query/terms.py.
    folding different     -> they stay unstable. Record the direction:
                             which side is narrower decides whether a
                             local answer over-matches or under-matches.

Only the owner runs this. No agent in this project spends credits.
"""

import local.archive.scrydex.scripts.probes.probe_lib as lib


NAME = "query_forms"

PATH = "/pokemon/v1/cards"

# Ordered simplest first so a refusal localises rather than just failing,
# which is the convention probe_card_search.py set. `bare_or` carries no
# parentheses; `grouped_or` is the same question with them, so the two
# together are the bisect the earlier 500 needs.
QUESTIONS = {
    "bare_or":       'name:Elsa OR name:Anna',
    "grouped_or":    '(name:Elsa OR name:Anna)',
    "bare_negation": 'name:Charizard -subtypes:ex',
    "folded_exact":  '!name:"Charizard"',
    "folded_lower":  '!name:"charizard"',
    "accent_marked": '!supertype:"Pokémon"',
    "accent_plain":  '!supertype:"Pokemon"',
}

ASKS = {
    "bare_or":       "is there a clause-level OR at all, with no parentheses",
    "grouped_or":    "do the parentheses break it -- the form `|` emits today",
    "bare_negation": "does the API's own documented `-field:v` work",
    "folded_exact":  "the control for case: the spelling the payload carries",
    "folded_lower":  "does the API fold case -- equal counts mean it does",
    "accent_marked": "the control for accents: the payload's own spelling",
    "accent_plain":  "does the API fold accents -- equal counts mean it does",
}

# The pairs read against each other rather than against the control.
PAIRS = (
    ("folded_exact", "folded_lower", "case"),
    ("accent_marked", "accent_plain", "accents"),
)


def total_count(body) -> int | None:
    """The API's own count of the collection, or `None` if unreadable."""
    if not isinstance(body, dict):
        return None
    count = body.get("total_count")
    return count if isinstance(count, int) else None


def verdict(control: int, response: dict) -> str:
    """What one question's page says about whether `q` took."""
    if response["status"] != 200:
        return f"rejected -- HTTP {response['status']}"

    count = total_count(response["body"])
    if count is None:
        return "unreadable -- the envelope is not what the SDK expects"
    if count == control:
        return f"ignored -- total_count is still {count:,}, billed in full"
    return f"filtered -- total_count {count:,} of {control:,}"


def folding(results: dict, left: str, right: str, what: str) -> str:
    """What one pair of spellings says about folding."""
    counts = [
        results.get(name, {}).get("total_count")
        for name in (left, right)
    ]
    if any(count is None for count in counts):
        return f"{what}: unreadable -- one of the pair did not answer"
    if counts[0] == counts[1]:
        return (
            f"{what}: folded -- both spellings answer {counts[0]:,}, so a "
            f"loose text term can be routed locally"
        )
    return (
        f"{what}: not folded -- {left} is {counts[0]:,} and {right} is "
        f"{counts[1]:,}; text terms stay unstable"
    )


async def main() -> None:
    lib.confirm(
        cost=1 + len(QUESTIONS),
        what=(
            f"one unfiltered request for {PATH} as a control, then one per "
            f"query form: {', '.join(QUESTIONS)}"
        ),
        assume_yes=ARGS.yes,
    )

    results = {}

    async with lib.client() as http:
        first = lib.record_response(
            await http.get(PATH, params={"page_size": 1})
        )
        control = total_count(first["body"])
        print(f"\ncontrol -> {first['status']}, total_count={control}")

        if first["status"] != 200 or control is None:
            raise SystemExit(
                f"The unfiltered request failed ({first['status']}). "
                f"Nothing below can be read against it. Record this in "
                f"api-endpoints.md and stop here."
            )

        for name, query in QUESTIONS.items():
            response = lib.record_response(
                await http.get(PATH, params={"page_size": 1, "q": query})
            )
            answer = verdict(control, response)
            results[name] = {
                "q":           query,
                "asks":        ASKS[name],
                "status":      response["status"],
                "total_count": total_count(response["body"]),
                "verdict":     answer,
            }
            # A refusal is the interesting answer here, so the body is
            # kept: the message is what says which part of the query the
            # parser objected to.
            if response["status"] != 200:
                results[name]["body_text"] = response["body_text"][:2000]

            print(f"\n{name}: {ASKS[name]}")
            print(f"  q={query}")
            print(f"  -> {answer}")

    print()
    for left, right, what in PAIRS:
        print(folding(results, left, right, what))

    state = {
        "probe":     NAME,
        "armed_at":  lib.now(),
        "path":      PATH,
        "control":   control,
        "questions": results,
        "folding":   [
            folding(results, left, right, what) for left, right, what in PAIRS
        ],
    }
    print(f"\nRecorded in {lib.save_state(NAME, state)}")
    print(
        "\nAmend the `## Unanswered` section of "
        "docs/_reference/api-endpoints.md -- the OR-form entry and the "
        "folding entry both come off it -- and follow it in the "
        "`## Unconfirmed` section of docs/_reference/queries.md."
    )

    def answer(name: str) -> str:
        return results.get(name, {}).get("verdict", "")

    grouped  = answer("grouped_or")
    negation = answer("bare_negation")

    if answer("bare_or").startswith("filtered"):
        print(
            "\nA bare clause-level OR is served. Then the earlier 500 was "
            "the parentheses: render `any_of` as `field:a OR field:b`, "
            "render `|` without its own parentheses, and take Op.ANY_OF, "
            "Op.NONE_OF and Op.OR out of `_REFUSED` in "
            "src/scrydex/query/lucene.py. `none_of` still needs the "
            "negation question below before it can be restored."
        )
    elif grouped.startswith("filtered"):
        print(
            "\nThe grouped OR is served after all, so the earlier 500 was "
            "something else in that query -- read both bodies in the state "
            "files side by side before changing the renderer."
        )
    else:
        print(
            "\nNeither OR form is served. Then `any_of`, `none_of`, `|` "
            "and `~` are local-only as a measured fact rather than an "
            "inference, and queries.md should say so."
        )

    if negation.startswith("filtered"):
        print(
            "\nBare negation works, which localises the earlier "
            "`-!field:value` 400 to the `!` marker rather than to the `-`. "
            "A `none_of` over plain strings has a form; one over enums "
            "still does not."
        )

    if all(
        folding(results, left, right, what).split(": ")[1].startswith("folded")
        for left, right, what in PAIRS
    ):
        print(
            "\nThe API folds both case and accents, and SQLite's LIKE "
            "folds case for ASCII only -- so the two still disagree on "
            "accented text. Widening `_MODE_STABLE` to text terms needs "
            "the local side folded to match first, which is the schema "
            "change docs/proposals/search-queries-proposals.md rejected "
            "as premature. It is no longer premature: raise it."
        )


if __name__ == "__main__":
    ARGS = lib.parser(__doc__, ("run",)).parse_args()

    lib.run(main)
