"""
Cogs
~~~~
One package per capability a player has, named for what they type:
`/draw`, `/binder`, `/level`, `/admin`. Each holds only Discord — the
cog, its views, embeds, pages and components — over a service in
`icollect.api`.

Named for the command, not the service
--------------------------------------
`cogs/binder/` sits over `api/collection/`, because a player types
`/binder` and a service answers about what they own. Where the two
names differ, this side takes the player's.

Discovered, not listed
----------------------
`ExtensionLoader` scans every immediate subpackage of each package
named in `config/discord/bot.yml` for an `async def setup(bot)`. A new
capability is a new directory with a `setup`, and nothing else has to
be told about it.

Was `icollect/extensions/`
--------------------------
It sat beside `bot/` as though it were a fourth stratum. It is not:
every module here imports discord.py, and the service half each one
was written around moved to `icollect.api` in phases 6 and 7. One
consequence is structural rather than cosmetic — Python runs
`icollect/bot/__init__.py` on the way to any leaf here, so importing a
cog loads `BotClient` whether it wanted it or not.
`tests/bot/test_extension_root_imports.py` measures each root
against that baseline rather than against nothing.
"""
