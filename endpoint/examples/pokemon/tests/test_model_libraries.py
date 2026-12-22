"""Covers one client whose operations use different model libraries."""
from __future__ import annotations
from dataclasses import dataclass
from typing import TypedDict

import msgspec
import pydantic
import pytest

from endpoint import (
    AdapterRegistry,
    namespace,
    operation,
    Namespace,
    OpMethod,
    Client,
)
from endpoint.testing import MockTransport
from captured import answer
from pokemon import PokeAPI


@pytest.fixture
def transport() -> MockTransport:
    return MockTransport([
        answer(
            "/api/v2/move/thunderbolt", "pokemon/move.json",
            "application/json; charset=utf-8",
        ),
    ])


# ── One Response, Four Model Systems ─────────────────────────────────────────

class PydanticMove(pydantic.BaseModel):
    id:    int
    name:  str
    power: int | None = None


class StructMove(msgspec.Struct):
    id:    int
    name:  str
    power: int | None = None


@dataclass
class DataMove:
    id:    int
    name:  str
    power: int | None = None


class DictMove(TypedDict):
    id:    int
    name:  str
    power: int | None


class MixedMoves(Namespace[DataMove]):
    PATH = "/move"

    @operation(OpMethod.GET, "/{key}")
    def data(self, key: str) -> DataMove: ...

    @operation(OpMethod.GET, "/{key}")
    def pydantic(self, key: str) -> PydanticMove: ...

    @operation(OpMethod.GET, "/{key}")
    def struct(self, key: str) -> StructMove: ...

    @operation(OpMethod.GET, "/{key}")
    def typed(self, key: str) -> DictMove: ...


class MixedAPI(Client):
    HOST    = PokeAPI.HOST
    ADAPTER = AdapterRegistry

    @namespace()
    def moves(self) -> MixedMoves: ...


def test_one_client_mixes_model_libraries(transport):
    moves = MixedAPI(transport=transport).moves
    built = [
        moves.data("thunderbolt"),
        moves.pydantic("thunderbolt"),
        moves.struct("thunderbolt"),
    ]
    assert [type(move) for move in built] == [DataMove, PydanticMove, StructMove]
    assert len({(move.id, move.name, move.power) for move in built}) == 1
    assert moves.typed("thunderbolt")["id"] == built[0].id
