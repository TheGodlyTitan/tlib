"""
Probe: does Gundam serve expansions?

docs/reference/api-endpoints.md has a dash in the Expansions column for
Gundam, and a dash there means "not found in the documentation", not
"does not exist". `GundamExpansionsResource.fetch` is written against a
path nobody has confirmed, so this asks the API directly.

    python probe_gundam_expansion.py              # the collection, 1 credit
    python probe_gundam_expansion.py --single     # both, 2 credits
    python probe_gundam_expansion.py --id GD01    # an id you already know
    python probe_gundam_expansion.py --yes        # skip the confirmation

    GET /gundam/v1/expansions         the collection -- the open question
    GET /gundam/v1/expansions/{id}    one expansion -- already answered

One request, one credit, and a 404 bills the same as a hit (recorded in
docs/reference/usage.md). The single-expansion endpoint is not sent for
again: a stored response in the local database already proves it works,
and this prints that evidence for free. `--single` re-sends it anyway,
for a second credit.

An id for `--single` comes from the local database too, since every
stored Gundam card carries its whole expansion. Without one, and without
--id, it is taken from the collection payload at no extra cost.

Credentials come from `ScrydexConfig`, which reads the
environment and then a local `.env` with no dependency of its own. Not
scripts/probes/probe_lib.py: that imports `python-dotenv`, which this
project neither declares nor installs.

Nothing is written to the database. The verdict is printed and nothing
else, because what it changes is a document, not a row.
"""
from __future__ import annotations
import argparse
import asyncio
import sqlite3
import json

import httpx

from scrydex import ScrydexConfig
from scrydex.http.client import BASE_URL


COLLECTION = "/gundam/v1/expansions"

TIMEOUT = 30.0


def local_db_paths(config: ScrydexConfig) -> list[str]:
    """
    Where a local database might be, nearest first.

    `scrydex.db` beside this script comes first, because that is the path
    harvest.py and __main__.py write to; the configured default is the
    fallback.
    """
    paths = ["scrydex.db"]
    if config.db_path:
        paths.append(str(config.db_path))
    return paths


def stored_single_response(config: ScrydexConfig) -> tuple[str, str] | None:
    """
    A stored response for a single-expansion request, or None.

    Free, and conclusive: a body in `scrydex_responses` under
    `/gundam/v1/expansions/{id}` is a request that was sent and answered.
    Nothing needs to be sent again to learn that the endpoint exists.
    """
    for path in local_db_paths(config):
        try:
            with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
                row = conn.execute(
                    "SELECT path, fetched_at FROM scrydex_responses "
                    "WHERE path LIKE ? AND path != ? "
                    "ORDER BY fetched_at DESC LIMIT 1",
                    (f"{COLLECTION}/%", COLLECTION),
                ).fetchone()
        except sqlite3.Error:
            continue
        if row:
            return row[0], row[1]

    return None


def local_expansion_id(config: ScrydexConfig) -> str | None:
    """
    An expansion id already paid for, or None.

    Free: it reads the local database, which only holds what some earlier
    card fetch already carried. `scrydex.db` beside this script comes
    first, because that is the path harvest.py and __main__.py write to;
    the configured default is the fallback. A missing file, or one from
    before the Gundam tables, is the same answer as an empty table.
    """
    for path in local_db_paths(config):
        try:
            with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
                row = conn.execute(
                    "SELECT id FROM scrydex_gundam_expansions LIMIT 1"
                ).fetchone()
        except sqlite3.Error:
            continue
        if row:
            print(f"Found a stored expansion id in {path}")
            return row[0]

    return None


def confirm(cost: int, what: str, assume_yes: bool) -> None:
    """State the cost and require a typed confirmation."""
    print(f"\nThis will send: {what}")
    print(f"Maximum credit cost: {cost}")

    if assume_yes:
        print("Proceeding (--yes).")
        return

    if input('Type "yes" to proceed: ').strip() != "yes":
        raise SystemExit("Aborted. Nothing was sent.")


def describe(response: httpx.Response) -> None:
    """Print what a response says about the endpoint behind it."""
    print(f"  status: {response.status_code} {response.reason_phrase}")

    try:
        body = response.json()
    except ValueError:
        print(f"  body:   {response.text[:400]!r}")
        return

    if response.is_error:
        print(f"  error:  {json.dumps(body)[:400]}")
        return

    data = body.get("data")
    print(f"  keys:   {sorted(body)}")

    if isinstance(data, list):
        print(f"  count:  {len(data)} of total_count={body.get('total_count')}")
        if data:
            print(f"  first:  {json.dumps(data[0])[:300]}")
    elif isinstance(data, dict):
        print(f"  fields: {sorted(data)}")
    else:
        print(f"  data:   {json.dumps(body)[:300]}")


async def main() -> None:
    config = ScrydexConfig()

    stored = stored_single_response(config)
    if stored:
        print("Already answered, from the local database, for free:")
        print(f"  GET {stored[0]} was answered at {stored[1]}")
        print(f"  so `GET {COLLECTION}/{{id}}` exists.")

    expansion_id = (ARGS.id or local_expansion_id(config)) if ARGS.single else None

    if ARGS.single and not expansion_id:
        print(
            "\n--single was asked for but no id is known; it will be taken "
            "from the collection payload if the collection answers."
        )

    confirm(
        cost=2 if ARGS.single else 1,
        what=(
            f"one request for {COLLECTION}"
            + (", one for a single expansion" if ARGS.single else "")
        ),
        assume_yes=ARGS.yes,
    )

    headers = {
        "X-Api-Key": config.api_key,
        "X-Team-ID": config.team_id,
        "Accept": "application/json",
    }

    async with httpx.AsyncClient(
        base_url=BASE_URL, headers=headers, timeout=TIMEOUT
    ) as http:
        print(f"\nGET {COLLECTION}")
        collection = await http.get(COLLECTION)
        describe(collection)

        # A collection that answers names its own ids, so the single-
        # expansion probe never has to guess one.
        if ARGS.single and not expansion_id and not collection.is_error:
            try:
                expansion_id = collection.json()["data"][0]["id"]
                print(f"\nTaking id {expansion_id} from the collection.")
            except (ValueError, KeyError, IndexError, TypeError):
                expansion_id = None

        single = None
        if expansion_id:
            print(f"\nGET {COLLECTION}/{expansion_id}")
            single = await http.get(f"{COLLECTION}/{expansion_id}")
            describe(single)

    print("\n--- Verdict ---")

    if not collection.is_error:
        print(
            f"The collection exists. api-endpoints.md's dash in the "
            f"Expansions column for Gundam is wrong: add "
            f"`GET {COLLECTION}` to its Gundam block, and a "
            f"`get_all_expansions` sweep is then worth building."
        )
    else:
        print(
            f"No collection: {COLLECTION} returned "
            f"{collection.status_code}. Leave that column as a dash."
        )

    if single is None and stored:
        print(
            f"`GET {COLLECTION}/{{id}}` was not re-sent: the stored "
            f"response above already proves it works, so the Expansions "
            f"column for Gundam is a yes either way."
        )
    elif single is None:
        print(
            f"`GET {COLLECTION}/{{id}}` was not probed. Nothing local "
            f"proves it works, so pass --single (with --id, or let the "
            f"collection supply one) to spend the second credit on it."
        )
    elif not single.is_error:
        print(
            f"`GET {COLLECTION}/{{id}}` works. "
            f"GundamExpansionsResource.fetch is sound, and the Expansions "
            f"column for Gundam is a yes."
        )
    else:
        print(
            f"`GET {COLLECTION}/{{id}}` returned {single.status_code}. "
            f"GundamExpansionsResource.fetch cannot work: its `get` still "
            f"serves the expansion a stored card carried, so drop the "
            f"`fetch` rather than the resource."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--single",
        action="store_true",
        help=(
            "also send GET /gundam/v1/expansions/{id} (a second credit; a "
            "stored response usually answers this for free)"
        ),
    )
    parser.add_argument(
        "--id",
        help="expansion id for --single (default: one found in the local db)",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="skip the typed confirmation",
    )
    ARGS = parser.parse_args()
    asyncio.run(main())
