"""Asserts the declared API types as the SDK author intends.

Not a test module. It is read by mypy and pyright, which is the only way
to check that the descriptors preserve a signature; nothing here runs.
"""
from __future__ import annotations

from minecraft import AsyncMinecraft, Minecraft

mc  = Minecraft()
amc = AsyncMinecraft()

# Blocking: a declared return type arrives as itself.
reveal_type(mc.servers.retrieve("srv_001"))
reveal_type(mc.servers.list(limit=5))
reveal_type(mc.servers.worlds.retrieve("srv_001", "wld_001"))

# Binding preserves the component type, and inference through it.
reveal_type(mc.servers.worlds.bind(server_id="srv_001"))
reveal_type(mc.servers.worlds.bind(server_id="srv_001").retrieve("s", "w"))

# Async: the same declarations arrive awaitable.
reveal_type(amc.servers.retrieve("srv_001"))
reveal_type(amc.servers.worlds.retrieve("srv_001", "wld_001"))
reveal_type(amc.servers.worlds.download("srv_001", "wld_001"))
reveal_type(amc.catalog.items(search="sword"))

# Class access stays introspectable.
reveal_type(Minecraft.servers)

# ── Congress.gov ────────────────────────────────────────────────────────────

from congress.client import AsyncCongress
from congress.models import BillType, LawType

cg = AsyncCongress(api_key="x")

reveal_type(cg.bills.list(limit=5))
reveal_type(cg.bills.item.retrieve(119, BillType.HR, 1))
reveal_type(cg.bills.item.bind(congress=119).actions.list())
reveal_type(cg.members.item.bind(bioguide_id="S001176").sponsored.list())
reveal_type(cg.congresses.current())
reveal_type(cg.congresses.retrieve(119))
reveal_type(cg.laws.by_type(119, LawType.PUBLIC))

# ── Other examples ───────────────────────────────────────────────────────────

from github import AsyncGitHub, GitHub
from jsonplaceholder import JSONPlaceholder, Post
from nws import ATOM_FEED, NWS
from pokemon import PokeAPI
from stripe import Stripe

repo  = GitHub().repositories.bind(owner="cli", repo="cli")
arepo = AsyncGitHub().repositories.bind(owner="cli", repo="cli")

reveal_type(cg.house_bills.actions)
reveal_type(NWS("x").alerts.active(["LA"]))
reveal_type(NWS("x").alerts.active.using(ATOM_FEED)(["LA"]))
reveal_type(repo.retrieve())
reveal_type(repo.issues.list())
reveal_type(arepo.issues.list())
reveal_type(repo.issues.list.pages(state="all"))
reveal_type(arepo.issues.list.pages(state="all"))

with JSONPlaceholder() as posts, PokeAPI() as poke, Stripe("sk_test_x") as pay:
    # A subclass survives its own `with` block.
    reveal_type(posts)
    reveal_type(posts.posts.list())
    reveal_type(posts.posts.retrieve(1))
    reveal_type(posts.request("GET", "/posts/1", Post))
    reveal_type(posts.request("GET", "/posts/1", Post | None))
    reveal_type(poke.resolve(poke.pokemon.retrieve(25).species))
    for listed in poke.species.list.items():
        reveal_type(poke.resolve(listed))
    reveal_type(pay.customers.list())
    reveal_type(pay.customers.list.items())
    reveal_type(poke.moves.list.items())
    reveal_type(repo.issues.list.items())
    reveal_type(arepo.issues.list.items())
    reveal_type(cg.bills.list.items())
    reveal_type(cg.house_bills.actions.list.items())
