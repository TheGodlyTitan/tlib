"""Asserts the declared API types as the SDK author intends.

Not a test module. It is read by mypy and pyright, which is the only way
to check that the descriptors preserve a signature; nothing here runs.
"""
from __future__ import annotations

from minecraft.client import AsyncMinecraft, Minecraft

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

reveal_type(cg.bills.search(limit=5))
reveal_type(cg.bills.item.retrieve(119, BillType.HR, 1))
reveal_type(cg.bills.item.bind(congress=119).actions.list())
reveal_type(cg.members.item.bind(bioguide_id="S001176").sponsored.list())
reveal_type(cg.congresses.current())
reveal_type(cg.laws.by_type(119, LawType.PUBLIC))
