"""
Probe: does the card collection endpoint serve ``q`` at all, and what does
it do with a query it cannot read?

Answers the first entry of the ``## Unanswered`` list in
docs/_reference/api-endpoints.md -- "Query parameters beyond pagination" --
which is phase 1 of docs/todo/search-queries/010-search-queries.md. The
search surface is already built and tested offline; what is unconfirmed is
only whether the ``q`` it renders is a parameter this endpoint reads.

A live search against this endpoint returned **HTTP 500** on 2026-11-27 --
``examples/03_search_queries.py``, the first page of the query at
queries.md's own example, with ``include`` and the pagination proved good
by 1,801 stored response rows that carry them. So ``q`` is not merely
unconfirmed: in the form the renderer emits, something in it is refused.
This probe is now also the bisect that says which part.

It matters because of something already measured and recorded at
api-endpoints.md:231-235: a parameter the API cannot read is *ignored
rather than rejected*, and the page is served at full cost. So a ``q`` the
endpoint does not serve is not an error a caller sees -- it is an
unfiltered page that looks like an answer and bills like one.

    python scripts/probes/probe_card_search.py run

One control and seven questions, one request each, so eight credits -- and
fewer if an early question is refused, since the ladder stops there. One
phase and no credit delta to wait for: the questions are about the
response, not the cost, and the costs are already recorded in usage.md.

Interpreting each answer:

    filtered    total_count fell below the control. The form works.
    ignored     total_count equals the control. The form was ignored, and
                the page was billed for nothing.
    rejected    a non-200. Better than ignored: it costs a credit and
                says so.

Question 5 of the phase -- which spelling of ``orderBy`` the API reads --
is probe_listing_sort.py in this directory, and is still unrun. Run that
one too while the quiet window is open; it settles `ListingSort` with it.

Only the owner runs this. No agent in this project spends credits.
"""

import local.archive.scrydex.scripts.probes.probe_lib as lib


NAME = "card_search"

PATH = "/pokemon/v1/cards"

# Recorded on `PokemonDomain`, read 2026-11-28. The control reads the
# live number; this is only what to expect of it.
CATALOGUE = 48_186

# Each question, as the SDK would render it, ordered simplest first so a
# rejection localises rather than just failing: `plain` carries no marker,
# no space, no parentheses and no non-ASCII, and each question below it
# adds exactly one of those. The first form the API refuses is the form
# that broke the live search. `exact` and `negated` are what the renderer
# emits for an enum, so if either is refused the exact marker is worth
# nothing and `none_of` on an enum has to raise rather than fall back to a
# looser form that silently over-excludes.
QUESTIONS = {
    "plain":    'name:Charizard',
    "spaced":   'name:Charizard supertype:Pokemon',
    "exact":    '!supertype:"Pokémon"',
    "group":    'subtypes:(Basic OR Stage)',
    "negated":  '-!subtypes:ex',
    "unknown":  'notafield:xyz',
    "fuzzy":    'name:charzard~1',
}

# What each question is for, printed with its answer so the output is
# readable on its own a month later.
ASKS = {
    "plain":   "is `q` served at all, in the simplest form that exists",
    "spaced":  "does a two-term AND survive -- httpx sends the space as `+`",
    "exact":   "does the exact marker parse, in the form an enum renders to",
    "group":   "does the parenthesised OR `any_of` renders to parse",
    "negated": "does the negated-exact form parse -- `none_of` on an enum needs it",
    "unknown": "is an unknown field ignored at full cost, or rejected",
    "fuzzy":   "is `fuzzy()` parsed, or ignored -- the one helper with no local form",
}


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
        if control != CATALOGUE:
            print(
                f"note: the catalogue is {control:,}, not the {CATALOGUE:,} "
                f"recorded on PokemonDomain. Update that docstring."
            )

        for name, query in QUESTIONS.items():
            response = lib.record_response(
                await http.get(PATH, params={"page_size": 1, "q": query})
            )
            answer = verdict(control, response)
            if name == "plain" and answer.startswith("rejected"):
                results[name] = {
                    "q":           query,
                    "asks":        ASKS[name],
                    "status":      response["status"],
                    "total_count": total_count(response["body"]),
                    "verdict":     answer,
                    "body_text":   response["body_text"][:2000],
                }
                print(f"\nplain: {ASKS[name]}")
                print(f"  q={query}")
                print(f"  -> {answer}")
                print(
                    "\nThe simplest `q` there is was rejected, so every "
                    "richer form below it would be too and none of those "
                    "answers would mean anything. Stopping here; the body "
                    "is in the state file."
                )
                break
            results[name] = {
                "q":      query,
                "asks":   ASKS[name],
                "status": response["status"],
                "total_count": total_count(response["body"]),
                "verdict": answer,
            }
            print(f"\n{name}: {ASKS[name]}")
            print(f"  q={query}")
            print(f"  -> {answer}")

    state = {
        "probe":     NAME,
        "armed_at":  lib.now(),
        "path":      PATH,
        "control":   control,
        "questions": results,
    }
    print(f"\nRecorded in {lib.save_state(NAME, state)}")
    print(
        "\nAmend the `## Unanswered` section of "
        "docs/_reference/api-endpoints.md, whose first entry reads "
        "\"Query parameters beyond pagination\", and record the five "
        "counts in docs/_reference/queries.md."
    )

    if results.get("exact", {}).get("verdict", "").startswith("ignored"):
        print(
            "\n`q` is ignored on this endpoint. Then search_cards against "
            "the API buys unfiltered pages at full price, and the API half "
            "of the feature has to be withdrawn -- `local=True` needs no "
            "API and would become the whole of it. Raise it before "
            "shipping."
        )

    negated = results.get("negated", {}).get("verdict", "")
    if negated.startswith(("ignored", "rejected")):
        print(
            "\nThe negated-exact form does not parse. `none_of` on an enum "
            "must then raise rather than fall back to `-field:\"value\"`, "
            "which over-excludes silently. See query/lucene.py."
        )

    if results.get("fuzzy", {}).get("verdict", "").startswith("ignored"):
        print(
            "\n`fuzzy()` is ignored and billed. Drop the helper rather "
            "than ship one that returns an unfiltered answer: it already "
            "raises under local=True, so it would have no working mode."
        )

    if results.get("unknown", {}).get("verdict", "").startswith("filtered"):
        print(
            "\nAn unknown field changed the count, which means it was not "
            "ignored. Read the body in the state file: whatever it did is "
            "not what api-endpoints.md:231-235 recorded for pagination."
        )


if __name__ == "__main__":
    ARGS = lib.parser(__doc__, ("run",)).parse_args()

    lib.run(main)
