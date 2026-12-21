"""Configuration: the precedence chain, files, and what a file may not carry.

Cost: 0 credits. Nothing here performs I/O beyond reading a file you wrote.

    python examples/06_configuration.py
"""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
from pathlib import Path

from scrydex_v1 import Scrydex, ScrydexConfig, errors


async def main(_client: Scrydex | None = None) -> None:
    # Four sources, highest precedence first:
    #
    #   1. the constructor argument
    #   2. the environment          SCRYDEX_API_KEY, SCRYDEX_TEAM_ID,
    #                               SCRYDEX_PLAN, SCRYDEX_CACHE_ENABLED,
    #                               SCRYDEX_CACHE_PATH
    #   3. a configuration file     settings only, never credentials
    #   4. the SDK's own default
    #
    # Resolved once, then frozen. A running client cannot change behaviour
    # underneath you because something edited the environment.

    config = ScrydexConfig.resolve(api_key="from-argument", team_id="t")
    print(f"timeout      {config.timeout}")
    print(f"max_retries  {config.max_retries}")
    print(f"cache        {type(config.cache).__name__}")
    print(f"base_url     {config.base_url}")

    # A file, as a path or as a dict.
    settings = {
        "plan": "starter",
        "max_credits": 500,
        "timeout": 30.0,
        "language": "en",
        "cache": {"short_ttl": 600},
    }
    config = ScrydexConfig.resolve(api_key="k", team_id="t", file=settings)
    print(f"\nfrom a dict: timeout {config.timeout}, max_credits {config.max_credits}")

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "scrydex.json"
        path.write_text(json.dumps(settings), encoding="utf-8")
        config = ScrydexConfig.resolve(api_key="k", team_id="t", file=path)
        print(f"from a file: language {config.language!r}")

        # A configuration file may NOT carry credentials. The SDK refuses
        # them by name, which is what keeps such a file safe to commit.
        path.write_text(json.dumps({"api_key": "oops"}), encoding="utf-8")
        try:
            ScrydexConfig.resolve(team_id="t", file=path)
        except errors.ConfigError as exc:
            print(f"\nrefused in a file: {exc.field!r} — {exc}")

    # An unknown key is an error naming the field, rather than a mistyped
    # option looking as though it applied.
    try:
        ScrydexConfig.resolve(api_key="k", team_id="t", shrot_ttl=60)
    except errors.ConfigError as exc:
        print(f"unknown option:    {exc.field!r} — {exc}")

    # So is a value that cannot be right.
    for bad in ({"timeout": -1}, {"max_retries": -1}, {"max_credits": 0}):
        try:
            ScrydexConfig.resolve(api_key="k", team_id="t", **bad)
        except errors.ConfigError as exc:
            print(f"bad value:         {exc.field!r} — {exc}")

    # .env is read automatically when python-dotenv is installed, searching
    # upward from your working directory. It is not a dependency: without
    # it, nothing fails and nothing is loaded.
    print("\nA client built from the environment alone:")
    print("    async with Scrydex() as client: ...")


def environment_precedence() -> None:
    """The constructor beats the environment. **Reads the environment.**

    Not called by main(), because reading the environment means reading
    whatever credentials happen to be in it - including a .env the SDK
    loads for you.
    """
    os.environ["SCRYDEX_API_KEY"] = "from-environment"
    os.environ["SCRYDEX_TEAM_ID"] = "from-environment"
    try:
        print(ScrydexConfig.resolve().api_key)                     # from-environment
        print(ScrydexConfig.resolve(api_key="argument").api_key)   # argument
    finally:
        del os.environ["SCRYDEX_API_KEY"]
        del os.environ["SCRYDEX_TEAM_ID"]


if __name__ == "__main__":
    asyncio.run(main())
