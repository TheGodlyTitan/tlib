

"""
Handling errors within `scrydex.py` SDK.
"""

from __future__ import annotations
import logging
import asyncio

from scrydex import (
    ScrydexConfig,
    Scrydex,
)
from scrydex.errors import (
    ScrydexException,
    NotFoundError,
    AuthenticationError,
    AuthorizationError,
    CreditCapError,
    PlanAccessError,
)


LOG = logging.getLogger("scrydex.examples")

EXAMPLE_CONFIG = {
    "api_key": "YOUR_API_KEY",
    "team_id": "YOUR_TEAM_ID",
}


config = ScrydexConfig.from_dict(EXAMPLE_CONFIG)


async def main() -> None:

    config = ScrydexConfig.from_json("config.json")

    async with Scrydex(config) as client:

        try:
            card = await client.pokemon.get_card("not-a-card")
        except NotFoundError as e:
            # Raised when the requested data
            # endpoint does not exist in the API
            LOG.error(f"Card Not Found (path={e.path}).")
        except CreditCapError:
            # Raised when the requested data endpoint
            # blocks the response due to a credit cap
            # set on the API website account profile.
            LOG.warning("Credit Cap Hit: Unable to retrieve API data.")
        except AuthenticationError as e:
            # The API key or Team ID the client started with is not one
            # the API accepts. Nothing retries its way out of this.
            LOG.error(f"Authentication Failed: {e}")
        except AuthorizationError as e:
            # Credentials the API accepts, for a resource this account
            # may not read.
            LOG.error(f"Not Authorized: {e}")
        except PlanAccessError as e:
            # The account's plan does not include the resource asked
            # for -- see `client.plan`.
            LOG.error(f"Plan Access: {e}")
        except ScrydexException as e:
            # Every error the SDK raises is one of these, so a single
            # catch here is the whole surface -- storage, models and
            # library failures included.
            LOG.exception(f"Unhandled SDK failure: {type(e).__name__}: {e}")

        # Getting: the local database first, the API when the database
        # has nothing to answer with.
        card = await client.pokemon.get_card("me2-125")
        print(f"Card: {card.name} (ID: {card.id})")

        # And `sync_cards` buys it again whatever is stored -- see
        # 12_syncing_data.py.
        await client.pokemon.sync_cards(card_id="me1-1")


if __name__ == "__main__":
    asyncio.run(main())