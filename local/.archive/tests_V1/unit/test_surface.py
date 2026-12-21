"""The public surface. docs/reference/architecture.md "Public imports".

This is the stratum a major version is required to change, which is why it
is settled last among the code stages and why it is tested rather than
reviewed. Every test here is about a name: where it is imported from,
whether it is in ``__all__``, and whether two ways of reaching the same
resource reach the same object.

Nothing here sends anything. Most of it does not even build a client.
"""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

import httpx
import pytest

import scrydex_v1
import scrydex_v1.pokemon
from scrydex_v1 import PokemonClient, Scrydex
from scrydex_v1.cache import CacheConfig
from scrydex_v1.clients import PokemonNamespace

from archive.tests.unit.test_resources import SENTINEL, USAGE

pytestmark = pytest.mark.anyio

SOURCE = Path(scrydex_v1.__file__).parent

# The v1.0 public surface: the package root plus every directory
# architecture.md's tree populates. The other domain packages hold enum
# sketches for games v1.0 does not ship, and are not part of it — roadmap
# Open Question 24.
PUBLIC = ("pokemon", "clients", "models", "resources", "cache", "usage", "http")


def methods(one: object) -> set[str]:
    """The public callables of a resource, which is what a caller learns."""
    return {
        name
        for name in dir(one)
        if not name.startswith("_") and callable(getattr(one, name))
    }


@pytest.fixture
def clients(mock_api, tmp_path: Path):
    """One unified client and one domain client, over separate everything."""

    def factory():
        built = []
        for name in ("unified", "domain"):
            transport = mock_api(httpx.Response(200, json=USAGE))
            built.append(
                (Scrydex if name == "unified" else PokemonClient)(
                    SENTINEL,
                    "team-1",
                    plan="starter",
                    cache=CacheConfig(path=tmp_path / name / "scrydex.db"),
                    transport=transport,
                )
            )
        return tuple(built)

    return factory


# --- The two paths to a resource --------------------------------------------


def test_both_clients_expose_the_same_resource_with_the_same_methods(
    clients,
) -> None:
    """clients.md: anything learned on one transfers to the other.

    The guarantee is structural rather than asserted into place:
    ``PokemonNamespace`` is the one list of this domain's resources, and
    both clients build it.
    """
    unified, domain = clients()
    for name in ("cards", "expansions", "sealed", "listings"):
        mine = getattr(unified.pokemon, name)
        theirs = getattr(domain, name)
        assert type(mine) is type(theirs)
        assert methods(mine) == methods(theirs)
        assert "get" in methods(mine) and "fetch" in methods(mine)


def test_the_unified_client_reaches_a_resource_through_its_domain(clients) -> None:
    unified, _ = clients()
    assert isinstance(unified.pokemon, PokemonNamespace)
    assert unified.pokemon.cards.endpoint == "pokemon/cards"


def test_both_clients_share_one_set_of_infrastructure(clients) -> None:
    """One transport, one cache and one usage manager per client, handed down."""
    unified, domain = clients()
    assert unified.pokemon.cards._http is unified._http
    assert unified.pokemon.sealed._cache is unified._cache
    assert domain.listings._usage is domain._usage


# --- What a domain does not serve -------------------------------------------


async def test_a_resource_the_domain_does_not_serve_fails_at_attribute_level(
    clients,
) -> None:
    """Price history is unreachable on this plan (D-12), so it is not there.

    An ``AttributeError`` from Python, raised before any request object
    exists — which is the point: the alternative is a 404 that cost a
    credit.
    """
    unified, domain = clients()
    async with unified, domain:
        for holder in (unified.pokemon, domain):
            with pytest.raises(AttributeError):
                holder.price_history
        with pytest.raises(AttributeError):
            unified.pokemon.vision
        # Nothing was sent to find that out. The one request each client
        # made is the account read it makes on entering its context.
        assert unified._usage.tracker.endpoints == {}
        assert domain._usage.tracker.endpoints == {}


def test_the_unified_client_holds_only_the_domains_that_ship(clients) -> None:
    """v1.0 is Pokémon. A domain arrives with its resources, not before."""
    unified, _ = clients()
    assert {name for name in vars(unified) if not name.startswith("_")} == {
        "pokemon"
    }


# --- The facade -------------------------------------------------------------


def test_the_star_import_is_the_whole_domain_and_nothing_else() -> None:
    namespace: dict[str, object] = {}
    exec("from scrydex.pokemon import *", namespace)
    exported = {name for name in namespace if not name.startswith("__")}

    assert exported == set(scrydex_v1.pokemon.__all__)
    # Four models, five enums, four resources.
    assert len(exported) == 13
    # Nothing from another domain, and nothing from the runtime strata.
    assert not {name for name in exported if name.startswith(("MTG", "Lorcana"))}


def test_the_facade_is_re_exports_only() -> None:
    """architecture.md: no logic, no classes, no conditional imports.

    Read as a syntax tree rather than as lines, because a docstring that
    happens to contain the word ``from`` is not a statement.
    """
    tree = ast.parse((SOURCE / "pokemon" / "__init__.py").read_text(encoding="utf-8"))
    for node in tree.body:
        match node:
            case ast.Import() | ast.ImportFrom():
                continue
            case ast.Expr(value=ast.Constant(value=str())):  # the docstring
                continue
            case ast.Assign(targets=[ast.Name(id="__all__")]):
                continue
            case _:
                pytest.fail(f"the facade holds a {type(node).__name__}")


def test_every_name_in_all_is_importable_from_its_facade() -> None:
    for module in ("scrydex", "scrydex.pokemon"):
        imported = importlib.import_module(module)
        for name in imported.__all__:
            assert hasattr(imported, name), f"{module}.{name}"


def test_every_public_module_declares_all() -> None:
    """``__all__`` is the public API, so a module without one has none.

    ``cache/``, ``usage/`` and ``http/`` are in: a caller reaches
    ``CacheConfig`` and ``Plan`` through them. ``cache/backends/`` is the
    one exception, and it earns it by exporting nothing at all — a package
    marker with no names cannot declare which of them are public.
    """
    modules = [
        *(SOURCE.glob("*.py")),
        *(path for name in PUBLIC for path in (SOURCE / name).rglob("*.py")),
    ]
    missing = [
        path.relative_to(SOURCE).as_posix()
        for path in sorted(modules)
        if "__pycache__" not in path.parts
        and "__all__" not in path.read_text(encoding="utf-8")
    ]
    assert missing == ["cache/backends/__init__.py"]


def test_the_two_documented_imports_are_enough() -> None:
    """architecture.md: the client and the domain, and nothing else needed."""
    namespace: dict[str, object] = {}
    exec(
        "from scrydex import Scrydex\n"
        "from scrydex.pokemon import PokemonCard, CardSupertype",
        namespace,
    )
    assert namespace["Scrydex"] is Scrydex


# --- Every endpoint the plan can reach --------------------------------------


def test_every_reachable_pokemon_endpoint_has_a_resource(clients) -> None:
    """api-endpoints.md's Pokémon list, minus the one D-12 makes unreachable.

    The paths are asserted as strings because they are what the transport
    sends: a resource that declared the wrong one would pass every other
    test in this suite.
    """
    unified, _ = clients()
    paths = {
        name: getattr(unified.pokemon, name).path
        for name in vars(unified.pokemon)
    }
    assert paths == {
        "cards": "pokemon/v1/cards",
        "expansions": "pokemon/v1/expansions",
        "sealed": "pokemon/v1/sealed",
        "listings": "pokemon/v1/listings",
    }
    # The collection and sub-resource forms of the same paths, which is the
    # rest of that list: /cards, /expansions, /expansions/{id}/cards.
    assert hasattr(unified.pokemon.cards, "all")
    assert hasattr(unified.pokemon.cards, "by_expansion")
    assert hasattr(unified.pokemon.expansions, "all")


def test_price_history_ships_nowhere_at_all() -> None:
    """D-12: unreachable rather than deferred, so there is nothing to find."""
    assert not (SOURCE / "pokemon" / "models" / "price_history.py").exists()
    assert "PriceHistory" not in str(scrydex_v1.pokemon.__all__)
    assert "price_history" not in [
        path.stem for path in (SOURCE / "pokemon" / "resources").glob("*.py")
    ]


# --- Credentials ------------------------------------------------------------


def test_no_module_in_the_package_names_a_credential() -> None:
    """errors.md and the inherited rules: credentials appear nowhere."""
    offenders = [
        path.relative_to(SOURCE).as_posix()
        for path in SOURCE.rglob("*.py")
        if "__pycache__" not in path.parts
        and SENTINEL in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
