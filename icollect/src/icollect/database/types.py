from __future__ import annotations
from typing import (
    Callable,
    Literal,
)

from sqlalchemy.orm.interfaces import ORMOption
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    AsyncSession,
    AsyncEngine
)


__all__ = (
    "AsyncSession",         # service facing: services take a session
    "AsyncEngine",          # service facing: testing generates engines
    "SessionMaker",         # internal composite: database uses sessionmaker
    "RelationLoader",       # internal composite: shared across repo files
    "RelationMap",          # internal composite: shared across repo files
    "CardRelation",         # internal composite: CardRepository's load= values
    "PrintRelation",        # internal composite: PrintRepository's load= values
    "SetRelation",          # internal composite: SetRepository's load= values
    "ExpansionRelation",    # internal composite: ExpansionRepository's load= values
    "SeriesRelation",       # internal composite: SeriesRepository's load= values
    "CopyRelation",         # internal composite: CopyRepository's load= values
    "PlayerRelation",       # internal composite: PlayerRepository's load= values
)

type SessionMaker    = async_sessionmaker[AsyncSession]

type RelationLoader = Callable[[], ORMOption]
type RelationMap    = dict[str, RelationLoader]

type PrintRelation     = Literal["card"]
type CardRelation      = Literal["prints", "pokedex", "set", "copies"]
type SetRelation       = Literal["rarities", "cards"]
type ExpansionRelation = Literal["sets", "series"]
type SeriesRelation    = Literal["expansions"]
type CopyRelation      = Literal["print", "card", "player"]
type PlayerRelation    = Literal["cards", "level", "balances", "pity"]
