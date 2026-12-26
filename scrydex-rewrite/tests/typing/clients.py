"""What a type checker must see on every client.

Never run. `tests/unit/clients/test_types.py` has mypy check it, and
`assert_type` fails for `Any` as for any other wrong type.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Never, assert_type

if TYPE_CHECKING:
    from scrydex import (
        GundamClient,
        LocalScrydex,
        LorcanaClient,
        MTGClient,
        OnePieceClient,
        PokemonClient,
        RiftboundClient,
        Scrydex,
    )
    from scrydex.pokemon import PokemonCard, PokemonExpansion, PokemonProduct
    from scrydex.mtg import MTGCard, MTGExpansion
    from scrydex.lorcana import LorcanaCard, LorcanaExpansion
    from scrydex.one_piece import OnePieceCard, OnePieceExpansion, OnePieceProduct
    from scrydex.gundam import GundamCard, GundamExpansion
    from scrydex.riftbound import RiftboundCard, RiftboundExpansion


# ── Pokemon ──────────────────────────────────────────────────────────────────

async def pokemon(
    alone: PokemonClient, every: Scrydex, local: LocalScrydex,
) -> None:
    assert_type(await alone.get_card(""), PokemonCard)
    assert_type(await alone.get_expansion(""), PokemonExpansion)
    assert_type(await alone.get_expansion_cards(""), list[PokemonCard])
    assert_type(await anext(alone.get_all_cards()), PokemonCard)
    assert_type(await anext(alone.get_all_expansions()), PokemonExpansion)
    assert_type(await alone.search_cards(name="").first(), PokemonCard | None)
    assert_type(
        await alone.search_expansions(name="").first(),
        PokemonExpansion | None,
    )
    assert_type(await alone.get_product(""), PokemonProduct)
    assert_type(await alone.get_expansion_products(""), list[PokemonProduct])
    assert_type(await anext(alone.get_all_products()), PokemonProduct)
    assert_type(
        await alone.search_products(name="").first(), PokemonProduct | None,
    )
    assert_type(await every.pokemon.get_card(""), PokemonCard)
    assert_type(await every.pokemon.get_expansion(""), PokemonExpansion)
    assert_type(await every.pokemon.get_expansion_cards(""), list[PokemonCard])
    assert_type(await anext(every.pokemon.get_all_cards()), PokemonCard)
    assert_type(
        await anext(every.pokemon.get_all_expansions()), PokemonExpansion,
    )
    assert_type(
        await every.pokemon.search_cards(name="").first(), PokemonCard | None,
    )
    assert_type(
        await every.pokemon.search_expansions(name="").first(),
        PokemonExpansion | None,
    )
    assert_type(await every.pokemon.get_product(""), PokemonProduct)
    assert_type(
        await every.pokemon.get_expansion_products(""), list[PokemonProduct],
    )
    assert_type(await anext(every.pokemon.get_all_products()), PokemonProduct)
    assert_type(
        await every.pokemon.search_products(name="").first(),
        PokemonProduct | None,
    )
    assert_type(await local.pokemon.get_card(""), PokemonCard)
    assert_type(await local.pokemon.get_expansion(""), PokemonExpansion)
    assert_type(await local.pokemon.get_expansion_cards(""), list[PokemonCard])
    assert_type(await anext(local.pokemon.get_all_cards()), PokemonCard)
    assert_type(
        await anext(local.pokemon.get_all_expansions()), PokemonExpansion,
    )
    assert_type(
        await local.pokemon.search_cards(name="").first(), PokemonCard | None,
    )
    assert_type(
        await local.pokemon.search_expansions(name="").first(),
        PokemonExpansion | None,
    )
    assert_type(await local.pokemon.get_product(""), PokemonProduct)
    assert_type(
        await local.pokemon.get_expansion_products(""), list[PokemonProduct],
    )
    assert_type(await anext(local.pokemon.get_all_products()), PokemonProduct)
    assert_type(
        await local.pokemon.search_products(name="").first(),
        PokemonProduct | None,
    )


# ── MTG ──────────────────────────────────────────────────────────────────────

async def mtg(
    alone: MTGClient, every: Scrydex, local: LocalScrydex,
) -> None:
    assert_type(await alone.get_card(""), MTGCard)
    assert_type(await alone.get_expansion(""), MTGExpansion)
    assert_type(await alone.get_expansion_cards(""), list[MTGCard])
    assert_type(await anext(alone.get_all_cards()), MTGCard)
    assert_type(await anext(alone.get_all_expansions()), MTGExpansion)
    assert_type(await alone.search_cards(name="").first(), MTGCard | None)
    assert_type(
        await alone.search_expansions(name="").first(), MTGExpansion | None,
    )
    assert_type(await every.mtg.get_card(""), MTGCard)
    assert_type(await every.mtg.get_expansion(""), MTGExpansion)
    assert_type(await every.mtg.get_expansion_cards(""), list[MTGCard])
    assert_type(await anext(every.mtg.get_all_cards()), MTGCard)
    assert_type(await anext(every.mtg.get_all_expansions()), MTGExpansion)
    assert_type(await every.mtg.search_cards(name="").first(), MTGCard | None)
    assert_type(
        await every.mtg.search_expansions(name="").first(),
        MTGExpansion | None,
    )
    assert_type(await local.mtg.get_card(""), MTGCard)
    assert_type(await local.mtg.get_expansion(""), MTGExpansion)
    assert_type(await local.mtg.get_expansion_cards(""), list[MTGCard])
    assert_type(await anext(local.mtg.get_all_cards()), MTGCard)
    assert_type(await anext(local.mtg.get_all_expansions()), MTGExpansion)
    assert_type(await local.mtg.search_cards(name="").first(), MTGCard | None)
    assert_type(
        await local.mtg.search_expansions(name="").first(),
        MTGExpansion | None,
    )
    # Last, since nothing after a call that never returns is checked.
    assert_type(await alone.get_product(""), Never)


# ── Lorcana ──────────────────────────────────────────────────────────────────

async def lorcana(
    alone: LorcanaClient, every: Scrydex, local: LocalScrydex,
) -> None:
    assert_type(await alone.get_card(""), LorcanaCard)
    assert_type(await alone.get_expansion(""), LorcanaExpansion)
    assert_type(await alone.get_expansion_cards(""), list[LorcanaCard])
    assert_type(await anext(alone.get_all_cards()), LorcanaCard)
    assert_type(await anext(alone.get_all_expansions()), LorcanaExpansion)
    assert_type(await alone.search_cards(name="").first(), LorcanaCard | None)
    assert_type(
        await alone.search_expansions(name="").first(),
        LorcanaExpansion | None,
    )
    assert_type(await every.lorcana.get_card(""), LorcanaCard)
    assert_type(await every.lorcana.get_expansion(""), LorcanaExpansion)
    assert_type(await every.lorcana.get_expansion_cards(""), list[LorcanaCard])
    assert_type(await anext(every.lorcana.get_all_cards()), LorcanaCard)
    assert_type(
        await anext(every.lorcana.get_all_expansions()), LorcanaExpansion,
    )
    assert_type(
        await every.lorcana.search_cards(name="").first(), LorcanaCard | None,
    )
    assert_type(
        await every.lorcana.search_expansions(name="").first(),
        LorcanaExpansion | None,
    )
    assert_type(await local.lorcana.get_card(""), LorcanaCard)
    assert_type(await local.lorcana.get_expansion(""), LorcanaExpansion)
    assert_type(await local.lorcana.get_expansion_cards(""), list[LorcanaCard])
    assert_type(await anext(local.lorcana.get_all_cards()), LorcanaCard)
    assert_type(
        await anext(local.lorcana.get_all_expansions()), LorcanaExpansion,
    )
    assert_type(
        await local.lorcana.search_cards(name="").first(), LorcanaCard | None,
    )
    assert_type(
        await local.lorcana.search_expansions(name="").first(),
        LorcanaExpansion | None,
    )
    # Last, since nothing after a call that never returns is checked.
    assert_type(await alone.get_product(""), Never)


# ── OnePiece ─────────────────────────────────────────────────────────────────

async def one_piece(
    alone: OnePieceClient, every: Scrydex, local: LocalScrydex,
) -> None:
    assert_type(await alone.get_card(""), OnePieceCard)
    assert_type(await alone.get_expansion(""), OnePieceExpansion)
    assert_type(await alone.get_expansion_cards(""), list[OnePieceCard])
    assert_type(await anext(alone.get_all_cards()), OnePieceCard)
    assert_type(await anext(alone.get_all_expansions()), OnePieceExpansion)
    assert_type(await alone.search_cards(name="").first(), OnePieceCard | None)
    assert_type(
        await alone.search_expansions(name="").first(),
        OnePieceExpansion | None,
    )
    assert_type(await alone.get_product(""), OnePieceProduct)
    assert_type(await alone.get_expansion_products(""), list[OnePieceProduct])
    assert_type(await anext(alone.get_all_products()), OnePieceProduct)
    assert_type(
        await alone.search_products(name="").first(), OnePieceProduct | None,
    )
    assert_type(await every.one_piece.get_card(""), OnePieceCard)
    assert_type(await every.one_piece.get_expansion(""), OnePieceExpansion)
    assert_type(
        await every.one_piece.get_expansion_cards(""), list[OnePieceCard],
    )
    assert_type(await anext(every.one_piece.get_all_cards()), OnePieceCard)
    assert_type(
        await anext(every.one_piece.get_all_expansions()), OnePieceExpansion,
    )
    assert_type(
        await every.one_piece.search_cards(name="").first(),
        OnePieceCard | None,
    )
    assert_type(
        await every.one_piece.search_expansions(name="").first(),
        OnePieceExpansion | None,
    )
    assert_type(await every.one_piece.get_product(""), OnePieceProduct)
    assert_type(
        await every.one_piece.get_expansion_products(""),
        list[OnePieceProduct],
    )
    assert_type(
        await anext(every.one_piece.get_all_products()), OnePieceProduct,
    )
    assert_type(
        await every.one_piece.search_products(name="").first(),
        OnePieceProduct | None,
    )
    assert_type(await local.one_piece.get_card(""), OnePieceCard)
    assert_type(await local.one_piece.get_expansion(""), OnePieceExpansion)
    assert_type(
        await local.one_piece.get_expansion_cards(""), list[OnePieceCard],
    )
    assert_type(await anext(local.one_piece.get_all_cards()), OnePieceCard)
    assert_type(
        await anext(local.one_piece.get_all_expansions()), OnePieceExpansion,
    )
    assert_type(
        await local.one_piece.search_cards(name="").first(),
        OnePieceCard | None,
    )
    assert_type(
        await local.one_piece.search_expansions(name="").first(),
        OnePieceExpansion | None,
    )
    assert_type(await local.one_piece.get_product(""), OnePieceProduct)
    assert_type(
        await local.one_piece.get_expansion_products(""),
        list[OnePieceProduct],
    )
    assert_type(
        await anext(local.one_piece.get_all_products()), OnePieceProduct,
    )
    assert_type(
        await local.one_piece.search_products(name="").first(),
        OnePieceProduct | None,
    )


# ── Gundam ───────────────────────────────────────────────────────────────────

async def gundam(
    alone: GundamClient, every: Scrydex, local: LocalScrydex,
) -> None:
    assert_type(await alone.get_card(""), GundamCard)
    assert_type(await alone.get_expansion(""), GundamExpansion)
    assert_type(await alone.get_expansion_cards(""), list[GundamCard])
    assert_type(await anext(alone.get_all_cards()), GundamCard)
    assert_type(await anext(alone.get_all_expansions()), GundamExpansion)
    assert_type(await alone.search_cards(name="").first(), GundamCard | None)
    assert_type(
        await alone.search_expansions(name="").first(), GundamExpansion | None,
    )
    assert_type(await every.gundam.get_card(""), GundamCard)
    assert_type(await every.gundam.get_expansion(""), GundamExpansion)
    assert_type(await every.gundam.get_expansion_cards(""), list[GundamCard])
    assert_type(await anext(every.gundam.get_all_cards()), GundamCard)
    assert_type(
        await anext(every.gundam.get_all_expansions()), GundamExpansion,
    )
    assert_type(
        await every.gundam.search_cards(name="").first(), GundamCard | None,
    )
    assert_type(
        await every.gundam.search_expansions(name="").first(),
        GundamExpansion | None,
    )
    assert_type(await local.gundam.get_card(""), GundamCard)
    assert_type(await local.gundam.get_expansion(""), GundamExpansion)
    assert_type(await local.gundam.get_expansion_cards(""), list[GundamCard])
    assert_type(await anext(local.gundam.get_all_cards()), GundamCard)
    assert_type(
        await anext(local.gundam.get_all_expansions()), GundamExpansion,
    )
    assert_type(
        await local.gundam.search_cards(name="").first(), GundamCard | None,
    )
    assert_type(
        await local.gundam.search_expansions(name="").first(),
        GundamExpansion | None,
    )
    # Last, since nothing after a call that never returns is checked.
    assert_type(await alone.get_product(""), Never)


# ── Riftbound ────────────────────────────────────────────────────────────────

async def riftbound(
    alone: RiftboundClient, every: Scrydex, local: LocalScrydex,
) -> None:
    assert_type(await alone.get_card(""), RiftboundCard)
    assert_type(await alone.get_expansion(""), RiftboundExpansion)
    assert_type(await alone.get_expansion_cards(""), list[RiftboundCard])
    assert_type(await anext(alone.get_all_cards()), RiftboundCard)
    assert_type(await anext(alone.get_all_expansions()), RiftboundExpansion)
    assert_type(
        await alone.search_cards(name="").first(), RiftboundCard | None,
    )
    assert_type(
        await alone.search_expansions(name="").first(),
        RiftboundExpansion | None,
    )
    assert_type(await every.riftbound.get_card(""), RiftboundCard)
    assert_type(await every.riftbound.get_expansion(""), RiftboundExpansion)
    assert_type(
        await every.riftbound.get_expansion_cards(""), list[RiftboundCard],
    )
    assert_type(await anext(every.riftbound.get_all_cards()), RiftboundCard)
    assert_type(
        await anext(every.riftbound.get_all_expansions()), RiftboundExpansion,
    )
    assert_type(
        await every.riftbound.search_cards(name="").first(),
        RiftboundCard | None,
    )
    assert_type(
        await every.riftbound.search_expansions(name="").first(),
        RiftboundExpansion | None,
    )
    assert_type(await local.riftbound.get_card(""), RiftboundCard)
    assert_type(await local.riftbound.get_expansion(""), RiftboundExpansion)
    assert_type(
        await local.riftbound.get_expansion_cards(""), list[RiftboundCard],
    )
    assert_type(await anext(local.riftbound.get_all_cards()), RiftboundCard)
    assert_type(
        await anext(local.riftbound.get_all_expansions()), RiftboundExpansion,
    )
    assert_type(
        await local.riftbound.search_cards(name="").first(),
        RiftboundCard | None,
    )
    assert_type(
        await local.riftbound.search_expansions(name="").first(),
        RiftboundExpansion | None,
    )
    # Last, since nothing after a call that never returns is checked.
    assert_type(await alone.get_product(""), Never)
