"""
Configuring the SDK.

`ScrydexConfig` holds every value the SDK accepts. Two are required --
`api_key` and `team_id` -- and everything else has a default, so the
shortest working configuration is no configuration at all.

Everything optional lives in a section for the part of the SDK it
controls: `http`, `storage`, `images` and `webhook`. Each section is a
model of its own -- `HTTPConfig`, `StorageConfig`, `ImagesConfig`,
`WebhookConfig` -- and a section left out is built with its defaults,
except `webhook`, whose absence turns webhooks off.

Each value can come from three places. Highest precedence first:

1. keyword arguments -- `ScrydexConfig(api_key=...)`, or the `overrides`
   on `from_dict` / `from_json`, which merge into a section rather than
   replacing it;
2. the mapping or JSON file passed to `from_dict` / `from_json`;
3. the environment -- `SCRYDEX_API_KEY`, `SCRYDEX_TEAM_ID`,
   `SCRYDEX_WEBHOOK_SECRET`.

The environment means the OS environment, then a `.env` file. That file is
resolved against the current working directory**, so a bare `.env` is
found only when the process started in the directory holding it. A service
or a scheduled job should set real environment variables instead.

A required value that no source supplies raises `ConfigError` naming the
variable it looked for. Nothing is ever written back to `os.environ`.
"""
from __future__ import annotations

import asyncio

from scrydex import Scrydex
from scrydex.account import Plan
from scrydex.config import (
    ScrydexConfig,
    StorageConfig,
    ImagesConfig,
    WebhookConfig,
)


EXAMPLE_CONFIG = {
    "api_key": "YOUR_API_KEY",
    "team_id": "YOUR_TEAM_ID",
}
"""A JSON document, which is the one shape `from_dict` reads.

Everywhere else here a section is built as the model it is.
"""


def building_the_configuration() -> None:
    """
    The four ways to build one. They differ only in where values come
    from.
    """

    # 1. From the environment alone. Required values are read from
    #    SCRYDEX_API_KEY / SCRYDEX_TEAM_ID, and every optional value
    #    keeps its default.
    config = ScrydexConfig()

    # 2. Directly. A value passed here beats the environment; one left
    #    out still falls back to it. Each section is its own model.
    config = ScrydexConfig(
        api_key = "YOUR_API_KEY",
        team_id = "YOUR_TEAM_ID",
        storage = StorageConfig(entity_ttl="PT6H"),
    )

    # 3. From a mapping -- a JSON document that has already been read.
    config = ScrydexConfig.from_dict(EXAMPLE_CONFIG)

    # 4. From a JSON file -- `from_dict` with the file read for you.
    #    `generating_a_config_file` below writes one.
    #    config = ScrydexConfig.from_json("scrydex.json")

    # Both loaders take keyword overrides, which win over the file or
    # mapping they were given. This is how one checked-in config file
    # serves a run that needs one value changed. An override naming a
    # section is merged into it key by key, which is what a mapping is
    # for here; a section model replaces the whole section instead.
    config = ScrydexConfig.from_dict(
        EXAMPLE_CONFIG, storage={"db_path": "scratch.db"},
    )

    # Whichever way it was built, this is what the SDK will run on.
    print(config.model_dump_json(indent=2))


def storage_options() -> None:
    """Where data is stored, and how long it stays good."""

    # `db_path` has three states, and the difference between the last
    # two is whether the field is passed at all:

    #  - left out: `scrydex.db` in the per-user cache directory for the
    #    operating system. This is the default, and it persists between
    #    runs, so a second run of the same script is largely free.
    config = ScrydexConfig(
        storage=StorageConfig(),
    )

    #  - a path: that file. The parent directory has to exist already.
    config = ScrydexConfig(
        storage=StorageConfig(
            db_path="my_application.db",
        ),
    )

    #  - `None`: no database at all. Nothing is written to disk and every
    #    `get_` reaches the API unless this same client already bought
    #    it. Useful for a test, expensive as a default.
    config = ScrydexConfig(
        storage=StorageConfig(
            db_path=None,
        ),
    )

    # The two TTLs decide when stored data is passed over and bought
    # again. `None` -- the default -- means forever, which is what keeps
    # a filled database free. Each takes seconds, an ISO 8601 duration
    # such as "PT1H", or a `timedelta`.
    config = ScrydexConfig(
        storage=StorageConfig(
            # Stored endpoint responses (pages of a search, say).
            endpoint_ttl=None,
            # Stored cards, expansions, listings and products. Prices
            # move, so an account that follows them wants a TTL here --
            # or a `sync_` call at the call site. See 06_syncing_data.py.
            entity_ttl="P1D",
        ),
    )

    # `max_response_bytes` caps the stored response bodies. `None` --
    # the default -- is no cap. Set it and the first connection a client
    # opens prunes the oldest *replayable* bodies until the rest fit;
    # nothing paid for is lost, so the file can legitimately stay over
    # the cap. Inspect and prune by hand through `client.storage`, and
    # run `prune(dry_run=True)` first on a database that matters.
    config = ScrydexConfig(
        storage=StorageConfig(
            max_response_bytes=256 * 1024 * 1024,
        ),
    )

    print(f"Database:   {config.storage.db_path}")
    print(f"Entity TTL: {config.storage.entity_ttl}")
    print(f"Cap:        {config.storage.max_response_bytes} bytes")


def webhook_options() -> None:
    """Receiving pushed events instead of polling. See 14_webhook_events.py."""

    # Webhooks are opt in: with no `webhook` section the client
    # receives no events, and a bare `WebhookConfig()` turns them on
    # with every default below.
    config = ScrydexConfig(
        webhook=WebhookConfig(
            # From the Scrydex dashboard, starting `whsec_`. Falls back
            # to SCRYDEX_WEBHOOK_SECRET, and is allowed to stay unset --
            # an account that receives no events has no secret to give.
            # Every delivery is verified against it, so a receiver
            # started without one raises rather than accepting unsigned
            # POSTs.
            secret="whsec_YOUR_SECRET",
            # The socket and route `client.run()` serves. Anything other
            # than the path gets a 404, and the public URL registered
            # with Scrydex has to reach this port through whatever
            # forwards to it. The host defaults to loopback, which
            # assumes that forwarder is on this machine; "0.0.0.0" is
            # the container case.
            host="127.0.0.1",
            port=8080,
            path="/scrydex",
        ),
    )

    # A path without a leading slash is normalised to one, because it is
    # compared against a request target that always has it.
    print(f"Listening on: {config.webhook.host}:{config.webhook.port}"
          f"{config.webhook.path}")


def plan_option() -> None:
    """Naming the account's plan instead of letting the SDK read it."""

    # Left unset, the plan is derived from the account's monthly credit
    # allowance when the client starts. That read costs no credit, and
    # is also what proves the API key and Team ID.
    config = ScrydexConfig()

    # Set it to skip that read, to correct a derivation the SDK got
    # wrong, or to name a plan whose allowance the SDK does not
    # recognise -- without one, a client refuses to start.
    config = ScrydexConfig(plan=Plan.GROWTH)

    # A plan also says which features the account reaches, which is how
    # the SDK refuses a gated call before it is sent.
    print(f"{config.plan}: {config.plan.monthly_credits} credits/month")


def generating_a_config_file() -> None:
    """Writing the JSON file `from_json` reads, rather than typing one."""

    # `generate_json` writes this configuration as JSON, and the JSON
    # Schema beside it as `<stem>.schema.json`. The file points at that
    # schema through a `$schema` key, which is what gives an editor the
    # key names, the types and the descriptions; `from_json` ignores
    # the key on the way back in. `schema=False` writes the file alone.
    ScrydexConfig(
        storage = StorageConfig(entity_ttl="PT6H"),
        images  = ImagesConfig(directory="card_art"),
    ).generate_json("scrydex.json")

    # Generating from the defaults instead gives a blank template to
    # edit by hand: every key the SDK accepts, each at its default.
    # An existing file is refused rather than replaced, because it may
    # hold values edited by hand, and `overwrite=True` is the opt in.
    ScrydexConfig().generate_json("scrydex.json", overwrite=True)

    # No secret is ever written: `api_key`, `team_id` and the webhook
    # secret go out as `null` whatever they held, which is the same
    # `null` that sends `from_json` back to the environment for them.
    # So a generated file is safe to check in, and a key kept in `.env`
    # survives the round trip.
    config = ScrydexConfig.from_json("scrydex.json")
    print(config.model_dump_json(indent=2))


async def using_the_configuration() -> None:
    """Handing it to a client."""

    # The config is optional. These two are the same thing: with no
    # config, the client builds `ScrydexConfig()` itself, filling the
    # required values from the environment.
    async with Scrydex():
        ...

    async with Scrydex(ScrydexConfig()):
        ...

    # To change anything optional, build the config and pass it. There
    # is no per-call override for these -- the config is the one place
    # the SDK reads them from.
    config = ScrydexConfig(storage=StorageConfig(db_path="my_application.db"))

    async with Scrydex(config) as client:
        # The config itself is the client's own business and is not read
        # back off it. What the client does expose is the plan it
        # resolved at startup, which is what gates the calls below it.
        print(f"Running on: {client.plan}")


async def main() -> None:
    building_the_configuration()
    # storage_options()
    # webhook_options()
    # plan_option()
    # generating_a_config_file()
    # await using_the_configuration()


if __name__ == "__main__":
    asyncio.run(main())
