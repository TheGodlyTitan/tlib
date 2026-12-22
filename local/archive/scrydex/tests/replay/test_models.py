"""Two rows of the coverage table: a real response, and a broken one.

    | A real response validates into its model              | replay |
    | A broken response raises ModelValidationError with raw
      data intact                                           | replay |

The first is proven against every record the corpus holds rather than one,
because the value of 17,270 paid-for records is that a model meets all of
them. The second cannot be proven against a real response — the corpus is
what the models accept, by construction — so it is proven against
``tests/fixtures/invalid/``, which is the exception testing.md names and
which is labelled synthetic in each file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import pytest

from scrydex_v1 import errors
from scrydex_v1.pokemon import PokemonCard, PokemonExpansion, PokemonProduct
from scrydex_v1.pokemon.resources import PokemonCardsResource

pytestmark = pytest.mark.anyio

# Which model each corpus path is a response from. The sub-collection
# ``expansions/<id>/cards`` is a page of cards served at the expansions
# path, which is why the longest match wins rather than the first segment.
MODELS = {
    "pokemon/cards": PokemonCard,
    "pokemon/expansions": PokemonExpansion,
    "pokemon/sealed": PokemonProduct,
}


def model_for(relative: str) -> type[Any] | None:
    """The model a corpus entry's records should parse as, or ``None``.

    ``None`` is price_history, which D-12 keeps out of v1.0 and which has
    no model to parse as. The entry stays in the corpus regardless: it is
    the only copy of that shape the project will own on Starter.
    """
    if relative.endswith("/cards") or "/cards/" in relative:
        return PokemonCard
    for prefix, model in MODELS.items():
        if relative.startswith(prefix):
            return model
    return None


def entry_records(payload: Any) -> list[Any]:
    """The records in one entry, whether it is a page, a record or a sample."""
    body = payload.get("data", payload) if isinstance(payload, dict) else payload
    if isinstance(body, list):
        return body
    return [body] if body is not None else []


def test_every_corpus_record_validates(
    corpus: list[tuple[Path, dict[str, Any]]],
) -> None:
    """Every one of them, and the failures reported together.

    Collected rather than raised one at a time: a model change that breaks
    forty expansions should say forty, not stop at the first.
    """
    failures: list[str] = []
    checked = 0
    for path, entry in corpus:
        relative = path.as_posix().split("/responses/", 1)[-1].removesuffix(".json")
        model = model_for(relative)
        if model is None:
            continue
        for record in entry_records(entry["payload"]):
            checked += 1
            try:
                model.model_validate(record)
            except Exception as exc:  # noqa: BLE001 — it is reported, not handled
                identifier = (
                    record.get("id") if isinstance(record, dict) else record
                )
                failures.append(f"{relative} {identifier}: {exc!r}"[:300])
    assert checked > 10_000, f"only {checked} records were checked"
    assert not failures, "\n".join(failures[:20])


def test_the_corpus_is_the_whole_pokemon_domain_that_v1_ships(
    corpus: list[tuple[Path, dict[str, Any]]],
) -> None:
    """Every shape a model exists for has a model matched to it.

    The guard on the test above: ``model_for`` returning ``None`` for
    everything would make it pass having checked nothing, and this is what
    notices a new corpus directory no model claims.
    """
    unclaimed = {
        path.as_posix().split("/responses/", 1)[-1].split("/")[1]
        for path, _ in corpus
        if model_for(path.as_posix().split("/responses/", 1)[-1].removesuffix(".json"))
        is None
    }
    assert unclaimed == {"price_history"}, (
        f"these corpus directories have no model claiming them: {unclaimed}"
    )


# --- the broken response ---------------------------------------------------


@pytest.fixture
def cards(replay_client) -> PokemonCardsResource:
    return replay_client.pokemon.cards


async def test_an_unknown_enum_value_raises_and_keeps_the_payload(
    cards: PokemonCardsResource, invalid_payload: Callable[[str], Any]
) -> None:
    """D-9's strict enums, on a response that is real except for one field."""
    payload = invalid_payload("pokemon_card_unknown_rarity.json")
    with pytest.raises(errors.ModelValidationError) as caught:
        cards._validate(payload)
    assert caught.value.raw_data == payload
    assert caught.value.raw_data["data"]["rarity"] == "Cosmic Ultra Secret Rare"
    assert caught.value.model is PokemonCard


async def test_a_removed_required_field_raises_and_keeps_the_payload(
    cards: PokemonCardsResource, invalid_payload: Callable[[str], Any]
) -> None:
    """The shape a removal would take, which is what drift detection fails on."""
    payload = invalid_payload("pokemon_card_missing_supertype.json")
    with pytest.raises(errors.ModelValidationError) as caught:
        cards._validate(payload)
    assert caught.value.raw_data == payload
    assert "supertype" not in caught.value.raw_data["data"]


async def test_a_response_with_no_envelope_raises_and_keeps_the_payload(
    cards: PokemonCardsResource, invalid_payload: Callable[[str], Any]
) -> None:
    payload = invalid_payload("pokemon_card_no_envelope.json")
    with pytest.raises(errors.ModelValidationError) as caught:
        cards._validate(payload)
    assert caught.value.raw_data == payload
    assert "data envelope" in str(caught.value)


def test_every_invalid_fixture_is_labelled_and_used(
    invalid_payload: Callable[[str], Any],
) -> None:
    """Nothing accumulates in there unexamined, and nothing is unlabelled.

    ``invalid_payload`` asserts the label, so loading each file is the
    check; the names are the three the tests above read.
    """
    directory = Path(__file__).resolve().parents[1] / "fixtures" / "invalid"
    on_disk = {path.name for path in directory.glob("*.json")}
    assert on_disk == {
        "pokemon_card_unknown_rarity.json",
        "pokemon_card_missing_supertype.json",
        "pokemon_card_no_envelope.json",
    }
    for name in on_disk:
        assert invalid_payload(name) is not None
