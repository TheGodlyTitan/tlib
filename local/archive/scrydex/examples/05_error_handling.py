"""Errors: the one distinction that matters, and the refusals that are free.

Cold-cache cost: 1 credit. Warm: 0.

    python examples/05_error_handling.py
"""

from __future__ import annotations

import asyncio

from scrydex_v1 import Scrydex, errors

CARD = "me2-125"


async def main(client: Scrydex) -> None:
    # The distinction worth building on:
    #
    #   UsageError  -> the SDK refused. Nothing sent, nothing spent.
    #   APIError    -> the request happened and the API said no. It billed.
    #
    # Retrying the first is free. Retrying the second costs again.
    print("ScrydexError")
    print("├── APIError            the API answered, and the answer was no")
    for name in (
        "AuthenticationError",
        "AuthorizationError",
        "NotFoundError",
        "RateLimitError",
        "CreditCapError",
        "ServerError",
        "PaginationError",
    ):
        assert issubclass(getattr(errors, name), errors.APIError)
        print(f"│   ├── {name}")
    print("├── HTTPError           the request never completed")
    print("│   └── TimeoutError")
    print("├── CacheError          local storage failed")
    print("├── ModelError")
    print("│   └── ModelValidationError")
    print("├── UsageError          the SDK refused. Nothing was sent")
    print("│   ├── UsageLimitError")
    print("│   └── FeatureUnavailableError")
    print("└── ConfigError")

    # ConfigError is raised at construction, before any I/O, and names the
    # field. Free.
    try:
        Scrydex(api_key="k", team_id="t", timeout=-1)
    except errors.ConfigError as exc:
        print(f"\nConfigError on {exc.field!r}: {exc}")

    # A collection method a resource does not have is an AttributeError
    # from Python. No request, no credit — which is the point: the API
    # serves sealed per identifier only, and finding that out through a
    # 404 would have cost money.
    try:
        client.pokemon.sealed.all()          # type: ignore[attr-defined]
    except AttributeError as exc:
        print(f"\nno such method, no request sent: {exc}")

    # fallback=False is the other free one: a cache miss returns None
    # rather than reaching for the API.
    absent = await client.pokemon.cards.get("no-such-card", fallback=False)
    print(f"cache miss, nothing sent: {absent}")

    # A cache hit, for contrast.
    card = await client.pokemon.cards.get(CARD)
    assert card is not None
    print(f"cache hit: {card.name}")


async def the_billed_ones(client: Scrydex) -> None:
    """The failures that cost money. **These send requests.**

    Not called by main(). Each one bills, including the 404.
    """
    try:
        await client.pokemon.cards.fetch("no-such-card")
    except errors.NotFoundError as exc:
        # The API answered, and the answer was negative. It still billed.
        print(f"404, and it cost a credit: {exc} ({exc.status_code})")

    try:
        await client.pokemon.cards.fetch(CARD)

    except errors.CreditCapError:
        # Your account's cap refused it. This refusal is the one that is
        # FREE — and it is absolute. Stop the run and raise the cap.
        print("the account credit cap refused this. Nothing more will send")
        raise

    except errors.RateLimitError:
        # The transport already retried this, honouring Retry-After, and
        # every attempt billed. Do not wrap it in a tight retry loop.
        print("rate limited after retries. Reduce concurrency")
        raise

    except errors.ModelValidationError as exc:
        # You already paid for this response, and it is in your cache.
        # raw_data is the whole payload, unmodified.
        print(f"{exc.model} could not parse the response")
        print(f"  the payload is on exc.raw_data ({len(str(exc.raw_data))} chars)")
        print(f"  pydantic's own detail: {exc.validation_error}")
        # Worth reporting, with credentials redacted: a strict enum meeting
        # a member that did not exist at release is exactly the failure
        # this project wants to hear about.

    except errors.TimeoutError:
        # Whether this billed is unknown — the request may have arrived.
        print("no answer inside timeout. Raise timeout=")
        raise

    except errors.ScrydexError as exc:
        # The one catch-all: everything this SDK raises, and nothing it
        # does not.
        print(f"{type(exc).__name__}: {exc}")
        raise


async def _run() -> None:
    async with Scrydex() as client:
        await main(client)


if __name__ == "__main__":
    asyncio.run(_run())
