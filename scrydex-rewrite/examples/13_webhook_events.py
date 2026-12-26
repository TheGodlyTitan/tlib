"""Handle the events Scrydex sends when prices or population reports change.

Set ``SCRYDEX_API_KEY``, ``SCRYDEX_TEAM_ID`` and ``SCRYDEX_WEBHOOK_SECRET``
first. `client.run()` listens on ``http://127.0.0.1:8080/scrydex``. Register a
public HTTPS URL at Scrydex that reaches it, through a proxy that does TLS and
limits request size and connections.

An event marks the stored data of its expansions as stale, for no credit. The
next read that asks for that data, such as with ``raw_prices=True``, buys it
again.
"""
from __future__ import annotations
import logging

from scrydex import Scrydex, ScrydexConfig, WebhookError, WebhookSignatureError
from scrydex.events import Event, PopulationUpdate, PriceUpdate
from scrydex.pokemon import PokemonClient
from scrydex.lib import TCG


LOG = logging.getLogger("scrydex.examples")


class PriceWatcher(PokemonClient):
    """A method named after an event handles it."""

    async def on_raw_price_update(self, event: PriceUpdate) -> None:
        for expansion_id in event.expansion_ids:
            # Spends credits. `max_age` is left out on purpose: it counts age
            # alone, and would keep the old prices.
            await self.sync_cards(expansion_id=expansion_id)


def build_client() -> Scrydex:
    """Return a client with handlers registered."""
    client = Scrydex(ScrydexConfig(webhook={}))

    # The function's name picks the event.
    @client.event
    async def on_graded_price_update(event: PriceUpdate) -> None:
        LOG.info("graded prices changed in %s", event.expansion_ids)

    @client.event
    async def on_price_update(event: PriceUpdate) -> None:
        LOG.info("%s prices changed (%s)", event.tcg, event.type)

    # Or name the event, and filter by game or expansion.
    @client.event("on_pop_report_update", tcg=TCG.POKEMON, expansion_ids="base1")
    async def watch_base_set(event: PopulationUpdate) -> None:
        cards = await client.pokemon.get_expansion_cards(
            "base1", pop_reports=True,
        )
        LOG.info("read %d population reports again", len(cards))

    @client.event
    async def on_event(event: Event) -> None:
        LOG.info("event %s", event.name)

    @client.event
    async def on_ready() -> None:
        LOG.info("listening")

    return client


async def handle_delivery(
    client: Scrydex, body: bytes, headers: dict[str, str],
) -> int:
    """Handle one delivery in your own web server, and return the status.

    Unlike `run`, this does not leave out a repeated delivery. If a handler is
    slow, run `client.dispatch` in a background task and answer first.
    """
    try:
        event = client.parse(body, headers)
    except WebhookSignatureError:
        return 401
    except WebhookError:
        return 400
    await client.dispatch(event)
    return 200


def main() -> None:
    # `run` sets up logging, and blocks until Ctrl+C. For one game only, run
    # `PriceWatcher(ScrydexConfig(webhook={}))` in the same way.
    build_client().run(log_level=logging.INFO)


if __name__ == "__main__":
    main()
