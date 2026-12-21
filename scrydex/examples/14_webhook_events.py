"""
Webhooks with the Scrydex client and the game clients.

Scrydex can push events to you (price changes, population report
changes) instead of you polling for them. There are two ways to handle
them, and both work on the unified ``Scrydex`` client and on the
game clients such as ``PokemonClient``:

1. Subclassing: define methods named after the event (``on_raw_price_update``).
2. Decorators:  register functions with ``@client.event``.

The handler's name decides which event it receives:

    on_raw_price_update      raw (ungraded) price changes
    on_graded_price_update   graded price changes
    on_price_update          both raw and graded price changes
    on_pop_report_update     population report changes
    on_event                 catch-all: every event, whatever its type
    on_ready                 the client has started and is listening

``on_event`` runs after the specific handler for an event, if there is one.
It receives the base ``Event``, so check ``isinstance`` or ``event.name``
before reading fields that only some events have. ``on_ready`` is the one
handler that takes no event: it announces a moment, not a change.

The unified client receives events from every game, so filter by game
(inside the handler, or with ``tcg=`` on the decorator). Game clients
are already scoped to one game, so no filter is needed.

Register your handlers, then call ``client.run()``. It starts the client,
configures logging, and blocks until you stop it (Ctrl+C). If you are
already inside a running event loop, use ``await client.start()`` instead.

-----------------------------------------------------------------------
Setup: this file will not receive anything until you do three things
-----------------------------------------------------------------------

This example does not work out of the box, and cannot. Scrydex
delivers to a URL *you* host, so only you can say where that is. Run it
unchanged and it will start, bind a port and sit there -- correctly, and
forever, because nothing is pointed at it yet.

1. Register an endpoint at https://scrydex.com/account/events.
   You give Scrydex a public HTTPS URL and pick the events it should
   send there.

2. Copy the signing secret. The same page shows a secret beginning
   ``whsec_``. Every delivery is signed with it, and the SDK verifies
   every delivery before a handler sees it -- an unsigned or
   wrongly-signed POST is answered ``401`` and goes no further. Without
   the secret the client refuses to start, rather than accepting
   whatever arrives on an open port.

   Put it in the environment::

       SCRYDEX_WEBHOOK_SECRET=whsec_...

   ...or pass it directly, as the config below does. The environment is
   the better habit: a secret in source is a secret in your git history.

3. Make the registered URL reach this process. The SDK binds a
   local port and answers one path:

       webhook.host   127.0.0.1   the interface to bind
       webhook.port   8080        the port to bind
       webhook.path   /scrydex    the one route that answers

   Getting the public URL from step 1 to that port is yours to arrange,
   and the SDK has no opinion about how. A reverse proxy, a tunnel for
   local development, a load balancer in front of a container -- all
   fine. The only requirement is that a POST to the URL you registered
   arrives at this host, port and path.

   The host defaults to loopback, so the forwarder is assumed to run on
   this machine. Set the section's ``host`` to ``"0.0.0.0"`` to be
   reachable from anywhere else -- a container publishing the port,
   most often.

   To check the wiring without waiting for a real price change, send the
   test delivery that https://scrydex.com/account/events offers. It is
   signed like any other, so it exercises the whole path.

Already have a web framework? Then skip the built-in listener entirely
and keep your own server. ``client.parse(body, headers)`` verifies a
delivery and returns the event; ``await client.dispatch(event)`` runs
the handlers. Answer ``200`` as soon as ``parse`` succeeds -- Scrydex
wants a reply within a second or two and retries up to four times -- and
dispatch after, so a slow handler never becomes a redelivery.

-----------------------------------------------------------------------
What an event costs
-----------------------------------------------------------------------

An event says *which expansions changed*, never what they changed to.

So when one arrives, the SDK does the only free thing: it marks the
stored data the event named as stale -- raw prices, graded prices or pop
reports, for every card in those expansions. Nothing is deleted, nothing
is requested, and the rest of each card stays exactly as bought. The
next ``get_`` that actually wants the cleared field pays for it once, so
you pay for the expansions you look at rather than the ones that moved.

That happens before your handlers run. Which means the laziest correct
handler is no handler at all: let the data go stale and let the next
lookup refill it. Spend credits in a handler only when you need the new
numbers *now* rather than at first use -- and remember an expansion is a
few hundred cards, so a handful of credits each time.
"""
from __future__ import annotations

import logging

from scrydex import Scrydex, PokemonClient, ScrydexConfig
from scrydex.lib import TCG, PriceType
from scrydex.events import Event, PriceUpdate, PopulationUpdate

log = logging.getLogger(__name__)

config = ScrydexConfig(
    storage={"db_path": "scrydex-test.db"},
    # The section being present at all is what turns webhooks on.
    webhook={
        # Better read from SCRYDEX_WEBHOOK_SECRET than written here.
        "secret": "whsec_replace_me",
        # Where this process listens. The public URL you registered has
        # to end up here; see step 3 above. Loopback is the default and
        # what a proxy or tunnel on this host needs; "0.0.0.0" is for a
        # container.
        "host": "127.0.0.1",
        "port": 8080,
        "path": "/scrydex",
    },
)


# ---------------------------------------------------------------------------
# 1. Subclassing the unified client
# ---------------------------------------------------------------------------
class MyClient(Scrydex):

    # Raw price changes
    async def on_raw_price_update(self, event: PriceUpdate) -> None:
        assert event.type == PriceType.RAW
        if event.tcg == TCG.POKEMON:  # Internal filtering
            await self._rebuy_raw_prices(event.expansion_ids)

    # Graded price changes
    async def on_graded_price_update(self, event: PriceUpdate) -> None:
        assert event.type == PriceType.GRADED
        self._log_expansion_updates(event.tcg, event.expansion_ids)

    # Raw and graded price changes (runs in addition to the two above)
    async def on_price_update(self, event: PriceUpdate) -> None:
        log.info("Price update (%s) in %s", event.type, event.tcg)

    # Population report changes
    async def on_pop_report_update(self, event: PopulationUpdate) -> None:
        # No refetch: the stored reports for these expansions are already
        # stale, so the next `get_card(pop_reports=True)` buys fresh ones
        # for the cards actually asked about. Nothing is spent here.
        self._log_expansion_updates(event.tcg, event.expansion_ids)

    # Catch-all: runs for every event, after its specific handler
    async def on_event(self, event: Event) -> None:
        log.debug("Event received: %s", event.name)
        if isinstance(event, PriceUpdate):
            log.debug("...a price update for %s", event.expansion_ids)

    # The client is up: plan read, port bound, handlers registered.
    # The one handler that takes no event.
    async def on_ready(self) -> None:
        path = self._config.webhook.path
        log.info(
            "Listening for events on %s", path,
        )

    # Your supporting methods

    async def _rebuy_raw_prices(self, expansion_ids: list[str]) -> None:
        """
        Buy the raw prices the event invalidated, now rather than at
        first use.

        This spends credits -- an expansion is a few hundred cards.
        Doing nothing is free and usually right: the rows are already
        marked stale, so the next lookup refills only what it reads.
        """
        for expansion_id in expansion_ids:
            cards = await self.pokemon.get_expansion_cards(
                expansion_id, raw_prices=True,
            )
            log.info("Refreshed %d cards in %s", len(cards), expansion_id)

    def _log_expansion_updates(
        self, tcg: TCG | None, expansion_ids: list[str],
    ) -> None:
        log.info("%s: updated expansions %s", tcg, ", ".join(expansion_ids))


# ---------------------------------------------------------------------------
# 2. Subclassing a game client
#    Already scoped to one game, so there is no game check to make.
# ---------------------------------------------------------------------------
class MyPokemonClient(PokemonClient):

    async def on_raw_price_update(self, event: PriceUpdate) -> None:
        for expansion_id in event.expansion_ids:
            # Spends credits. Drop this handler entirely to let the
            # stale-marking do the work for free.
            await self.get_expansion_cards(expansion_id, raw_prices=True)


# ---------------------------------------------------------------------------
# 3. Decorators on the unified client
# ---------------------------------------------------------------------------
def run_unified() -> None:
    client = Scrydex(config)

    # The function name decides the event.
    @client.event
    async def on_raw_price_update(event: PriceUpdate) -> None:
        assert event.type == PriceType.RAW

    # Or name the event explicitly, so the function can be called anything.
    # Several handlers can listen to the same event.
    @client.event("on_raw_price_update")
    async def second_raw_price_update_handler(event: PriceUpdate) -> None:
        log.info("Second handler: %s", event.expansion_ids)

    # Only receive events for one game...
    @client.event("on_pop_report_update", tcg=TCG.POKEMON)
    async def tcg_filtered_event_handler(event: PopulationUpdate) -> None:
        assert event.tcg == TCG.POKEMON

    # ...or only for specific expansions. The handler is also handed a
    # narrowed event: `expansion_ids` holds the matching ones and no others.
    @client.event("on_pop_report_update", expansion_ids=["base1"])
    async def expansion_filtered_event_handler(event: PopulationUpdate) -> None:
        assert event.expansion_ids == ["base1"]

    # Catch-all: every event, whatever its type.
    @client.event
    async def on_event(event: Event) -> None:
        log.debug("Event received: %s", event.name)

    # Filters work here too. Events without a game (client events
    # such as on_ready) don't match a game filter, so they are skipped.
    @client.event("on_event", tcg=TCG.POKEMON)
    async def pokemon_only_catch_all(event: Event) -> None:
        log.debug("Pokemon event: %s", event.name)

    # Takes no argument, unlike every handler above.
    @client.event
    async def on_ready() -> None:
        log.info("Listening. Nothing will arrive until the URL registered "
                 "at scrydex.com/account/events points at this port.")

    # Starts the client and blocks until stopped (Ctrl+C).
    # Logging is set up for the "scrydex" logger; every argument is optional.
    client.run(log_level=logging.INFO)


# ---------------------------------------------------------------------------
# 4. Decorators on a game client
# ---------------------------------------------------------------------------
def run_pokemon() -> None:
    client = PokemonClient(config)

    # No filter needed: every event is already a Pokemon event.
    @client.event
    async def on_raw_price_update(event: PriceUpdate) -> None:
        assert event.tcg == TCG.POKEMON

    # Filtering by game is not allowed on a game client.
    try:
        @client.event("on_raw_price_update", tcg=TCG.GUNDAM)
        async def parameter_not_allowed(event: PriceUpdate) -> None:
            pass
    except ValueError:
        print("Already scoped to Pokemon (PokemonClient)")

    # A handler of the wrong shape is refused where it was written,
    # rather than failing on the first delivery.
    try:
        @client.event
        async def on_ready(event: Event) -> None:
            pass
    except ValueError:
        print("on_ready takes no argument")

    # Custom logging: your own handler, a debug level, and the root logger too.
    client.run(
        log_handler = logging.FileHandler("scrydex.log"),
        log_level   = logging.DEBUG,
        root_logger = True,
    )


if __name__ == "__main__":
    # run() blocks, so only one client can run per process.
    # Subclass equivalent: MyClient(config).run()
    run_unified()
