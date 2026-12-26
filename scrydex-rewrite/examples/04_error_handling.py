"""Catch the SDK's errors.

Set ``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` first.
"""
from __future__ import annotations
import asyncio

from scrydex import (
    APIError,
    AuthenticationError,
    AuthorizationError,
    ConnectionFailedError,
    CreditCapError,
    NotFoundError,
    PlanAccessError,
    Scrydex,
    ScrydexException,
)


async def main() -> None:
    try:
        async with Scrydex() as client:
            await look_up(client, "not-a-card")
    except AuthenticationError as e:
        print(f"Check the API key and the team ID: {e}")
    except ScrydexException as e:
        print(f"{type(e).__name__}: {e}")


async def look_up(client: Scrydex, card_id: str) -> None:
    try:
        card = await client.pokemon.get_card(card_id, pop_reports=True)
    except NotFoundError as e:
        print(f"No {e.resource} with ID {e.id}")
    except PlanAccessError as e:
        print(f"The {e.plan} plan lacks {e.features}")
    except CreditCapError:
        # Catch it before AuthorizationError, which it is a kind of.
        print("The account's credit cap is reached")
    except AuthorizationError as e:
        print(f"Refused: {e.message}")
    except ConnectionFailedError as e:
        print(f"No response for {e.path}: {e.reason}")
    except APIError as e:
        print(f"The API failed with status {e.status_code}")
    else:
        print(card.name)


if __name__ == "__main__":
    asyncio.run(main())
