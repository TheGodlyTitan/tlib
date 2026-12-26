"""Check the public import surface and runtime dependencies.

Game facades expose the shared enums and the types in public annotations.
Concrete shared models derive from SharedModel and take a first parameter
bounded by TCGModel. The hierarchy itself is exempt.

The clients compose game namespaces. Shared code stays independent of games
at runtime. The vision response models use four games for VisionSupertype.
The module is importable without a client or a promised root export.
"""
from __future__ import annotations
from typing import get_args
from importlib.util import resolve_name
from importlib import import_module
from types import ModuleType
from datetime import date
from pathlib import Path
import subprocess
import ast
import sys

from pydantic import BaseModel
import pytest

from scrydex.models import (
    SharedModel,
    TCGModel,
)
import scrydex.errors
import scrydex.lib
import scrydex


ROOT = Path(scrydex.__file__).parent

TCGS = (
    "riftbound",
    "one_piece",
    "lorcana",
    "pokemon",
    "gundam",
    "mtg",
)

PACKAGES = (
    "scrydex",
    *(f"scrydex.{name}" for name in TCGS),
)


def _facade(name: str) -> ModuleType:
    return import_module(f"scrydex.{name}")


def _owned(annotation: object) -> set[type]:
    """Every class this package defines that `annotation` is built from.

    A parametrized pydantic generic -- `Envelope[PokemonCard]` -- is a class
    pydantic built on the spot, and its name is not an importable one. What a
    caller has to be able to import is the generic and the argument, so the
    alias is resolved into both.

    A shared model scoped to a game -- `CardImage[PokemonModel]` -- is the
    same situation one layer down: `SharedModel.__class_getitem__` builds the
    class, so its `__name__` is the subscription and nothing imports it under
    that. It records what it was built from in `__scope__`, which resolves
    into the shared model and the game base, and those are the two names
    the surface has to carry.
    """
    found: set[type] = set()
    if isinstance(annotation, type) and getattr(
        annotation, "__module__", "",
    ).startswith("scrydex"):
        scope   = getattr(annotation, "__scope__", None)
        generic = getattr(annotation, "__pydantic_generic_metadata__", None)
        if scope is not None:
            shared, args = scope
            found.add(shared)
            for arg in args:
                found |= _owned(arg)
        elif generic and generic["origin"] is not None:
            found.add(generic["origin"])
            for arg in generic["args"]:
                found |= _owned(arg)
        else:
            found.add(annotation)
    for arg in get_args(annotation):
        found |= _owned(arg)
    return found


# The current SDK's root list, with `ConnectionFailedError` added and
# `Migration` removed. An added or removed export must be made here too.
ROOT_NAMES = """
    APIError AccountUsage ApiDate AuthenticationError AuthorizationError
    CardCondition CardEntity CardImage CardMarketplace CardPrice CardVariant
    ConfigError ConfigModel ConnectionFailedError Coverage CoverageRepository
    CreditCapError CurrencyCode DailyUsage EntityModel ExpansionEntity
    Feature GradeCount GradeValue GradingCompany GundamClient HTTPConfig
    ImageClient ImageError ImageSize ImageType ImagesConfig LegalityStatus
    LibraryError ListOrEmpty ListingEntity LocalOnlyError LocalScrydex
    LorcanaClient MTGClient Marketplace ModelError ModelValidationError
    NotFoundError OnePieceClient Plan PlanAccessError PokemonClient
    PopulationReport Port PriceTrend PriceType ProductCondition ProductEntity
    PruneReport QueryError RateLimitError ResponseRepository RiftboundClient
    Scrydex ScrydexConfig ScrydexEnum ScrydexException ScrydexModel
    ScrydexStorage Seconds ServerError SharedModel StorageConfig StorageError
    StorageManager StorageMigrationError StorageRequiredError StorageStats
    StoredResponse StrList SyncResult TCG TCGModel TTL TrendPeriod URLPath
    UnknownPlanError UnsupportedLanguageError UnsupportedResourceError
    WebhookConfig WebhookError WebhookSignatureError default_cache_db
    default_cache_dir events get_env_fallback gundam lorcana mtg one_piece
    pokemon query riftbound setup_logging
""".split()

SURFACES = (*PACKAGES, "scrydex.query", "scrydex.events")

# `Annotated` aliases and constants carry no name of their own.
UNNAMED = {"ApiDate", "StrList", "EVENT_NAMES", "SIGNATURE_HEADER"}


def test_the_root_exports_exactly_these() -> None:
    assert sorted(scrydex.__all__) == sorted(ROOT_NAMES)


@pytest.mark.parametrize("package", SURFACES)
def test_no_name_is_exported_twice(package: str) -> None:
    exported = import_module(package).__all__
    assert len(exported) == len(set(exported))


@pytest.mark.parametrize("package", SURFACES)
def test_every_export_is_what_it_is_called(package: str) -> None:
    module = import_module(package)
    wrong  = []
    for name in module.__all__:
        value = getattr(module, name)
        # A shared model scoped to a game is named by its subscription.
        if name in UNNAMED or getattr(value, "__scope__", None) is not None:
            continue
        if isinstance(value, ModuleType):
            expected = f"{package}.{name}"
        else:
            expected = name
            origin   = getattr(value, "__module__", "")
            if not origin.startswith("scrydex"):
                wrong.append(f"{name} comes from {origin!r}")
        if getattr(value, "__name__", None) != expected:
            wrong.append(f"{name} is {value!r}")
    assert not wrong, f"{package}: {wrong}"


def test_the_unnamed_exports_are_what_they_say() -> None:
    from scrydex import events

    assert get_args(scrydex.ApiDate)[0] is date
    assert get_args(scrydex.StrList)[0].__origin__ is scrydex.ListOrEmpty
    assert "on_price_update" in events.EVENT_NAMES
    assert events.SIGNATURE_HEADER == "x-scrydex-signature"


@pytest.mark.parametrize("package", SURFACES)
def test_every_exported_name_is_bound(package: str) -> None:
    module  = import_module(package)
    missing = [name for name in module.__all__ if not hasattr(module, name)]
    assert not missing, f"{package}.__all__ advertises unbound {missing}"


def test_every_exception_is_exported_from_the_package() -> None:
    """An exception a `Raises` section names is part of the surface.

    The converse of the check above: that one holds `__all__` to what is
    bound, this one holds it to what the documentation already promises.
    Weakening it to make a commit green is the wrong direction -- a new
    exception in `errors.py` belongs in both tuples.
    """
    exported = scrydex.errors.__all__
    missing  = set(exported) - set(scrydex.__all__)
    assert not missing, f"scrydex.__all__ omits {sorted(missing)}"


@pytest.mark.parametrize("tcg", TCGS)
def test_every_type_in_a_public_annotation_is_publicly_importable(
    tcg: str,
) -> None:
    facade    = _facade(tcg)
    reachable = set(scrydex.__all__) | set(facade.__all__)

    unreachable: set[str] = set()
    for name in facade.__all__:
        model = getattr(facade, name)
        if not (isinstance(model, type) and issubclass(model, BaseModel)):
            continue
        for field in model.model_fields.values():
            for owned in _owned(field.annotation):
                if owned.__name__ not in reachable:
                    unreachable.add(f"{model.__name__}.{owned.__name__}")

    assert not unreachable, (
        f"types in scrydex.{tcg}'s public annotations that neither "
        f"`scrydex` nor `scrydex.{tcg}` exports: {sorted(unreachable)}"
    )


@pytest.mark.parametrize("tcg", TCGS)
def test_language_is_the_games_own(tcg: str) -> None:
    facade = _facade(tcg)
    assert "Language" in facade.__all__
    assert facade.Language is import_module(f"scrydex.{tcg}.enums").Language


@pytest.mark.parametrize(
    "name",
    (
        "Language",
        "LanguageCode",
        "BaseClient",
        "BaseResource",
        "CardNamespace",
        "Namespace",
        "TCGClient",
    ),
)
def test_withdrawn_from_the_root(name: str) -> None:
    assert name not in scrydex.__all__
    assert not hasattr(scrydex, name), (
        f"`from scrydex import *` still binds {name}"
    )


def test_vision_is_still_importable_just_not_promised() -> None:
    """Keep vision available through explicit import only."""
    assert "vision" not in scrydex.__all__
    assert import_module("scrydex.vision") is not None
    assert "vision" not in scrydex.__all__


def test_root_import_leaves_vision_unloaded() -> None:
    """Check the initial package state in a fresh interpreter."""
    check = "import scrydex, sys; assert 'scrydex.vision' not in sys.modules"
    subprocess.run([sys.executable, "-c", check], cwd=ROOT.parent, check=True)


@pytest.mark.parametrize(
    ("game", "name"),
    (
        ("pokemon", "LegalityStatus"),
        ("lorcana", "LegalityStatus"),
        ("pokemon", "ProductCondition"),
        ("one_piece", "ProductCondition"),
    ),
)
def test_game_reexports_shared_enum(game: str, name: str) -> None:
    """Require the game facade to export the shared enum itself."""
    facade = _facade(game)
    assert name in facade.__all__
    assert getattr(facade, name) is getattr(scrydex.lib, name)


def test_legality_formats_are_game_specific() -> None:
    """Keep each game's legality formats distinct."""
    assert _facade("pokemon").LegalityFormat is not _facade("lorcana").LegalityFormat


def test_one_version() -> None:
    from scrydex.__about__ import __version__

    assert scrydex.__version__ is __version__


def test_every_shared_model_is_a_shared_model_scoped_by_tcg() -> None:
    """Each concrete shared model has one shape, scoped to a game.

    A model whose *shape* varies by game belongs in that game's package. A
    type parameter means something else here. `CardMarketplace` once carried a
    `[DomainT]` its body never used and four of six games never supplied; a
    `SharedModel`'s first parameter is not that. It is the game the shape is
    scoped to, it bounds on `TCGModel`, and it is what makes the marketplaces
    on a Pokemon card `PokemonModel` instances without a
    `PokemonCardMarketplace` existing.

    So the mechanical half of the rule is now the positive one: every shared
    model is a `SharedModel`, and its first type parameter is the game.
    """
    import scrydex.models as models

    hierarchy = {
        "ScrydexModel", "TCGModel", "is_tcg_base", "EntityModel",
        "CardEntity", "ExpansionEntity", "ProductEntity", "ListingEntity",
        "SharedModel",
    }
    assert hierarchy.issubset(models.__all__)
    wrong: list[str] = []
    for name in models.__all__:
        if name in hierarchy:
            continue
        model = getattr(models, name)
        if not issubclass(model, SharedModel):
            wrong.append(f"{name} is not a SharedModel")
            continue
        params = getattr(model, "__type_params__", ())
        if not params:
            wrong.append(f"{name} declares no game parameter")
        elif params[0].__bound__ is not TCGModel:
            wrong.append(
                f"{name}'s first parameter is bound by "
                f"{params[0].__bound__!r}, not TCGModel",
            )

    assert not wrong, (
        f"shared models that are not scoped by game: {wrong}. A concrete "
        f"shared model is a `SharedModel` generic over `D: TCGModel`; "
        f"one whose shape varies by game belongs in that game's package."
    )


def _runtime_dependencies(source: str, path: Path) -> list[str]:
    """Resolve static imports to direct children of scrydex at runtime."""
    package = ".".join(("scrydex", *path.parent.parts))
    tree    = ast.parse(source, filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and ast.unparse(node.test) in (
            "TYPE_CHECKING", "typing.TYPE_CHECKING",
        ):
            node.body.clear()
    targets = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            targets.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            targets.extend(f"{base}.{alias.name}" for alias in node.names)
    return [name.split(".")[1] for name in targets if name.startswith("scrydex.")]


@pytest.mark.parametrize(
    ("directory", "source", "expected"),
    (
        ("core", "from scrydex import pokemon as game", ["pokemon"]),
        ("core", "from .. import pokemon", ["pokemon"]),
        ("storage/repositories", "from ...pokemon.models import Card", ["pokemon"]),
        ("storage/repositories", "from ... import clients", ["clients"]),
        ("core", "import os, scrydex.clients.local as local", ["clients"]),
        ("core", "if TYPE_CHECKING:\n    import scrydex.mtg", []),
        (
            "core",
            "if typing.TYPE_CHECKING:\n    import scrydex.mtg\n"
            "else:\n    import scrydex.pokemon",
            ["pokemon"],
        ),
    ),
)
def test_runtime_dependencies(directory: str, source: str, expected: list[str]) -> None:
    """Resolve imports relative to the containing package."""
    path = Path(directory) / "example.py"
    assert _runtime_dependencies(source, path) == expected


@pytest.mark.parametrize("package", sorted(
    path.stem for path in ROOT.iterdir()
    if path.stem not in {*TCGS, "__init__", "__pycache__", "clients", "vision"}
    and path.suffix in {"", ".py"} and path.stem != "py"
))
def test_the_shared_layer_imports_no_tcg_and_no_client(package: str) -> None:
    """Check game dependencies and the stricter client boundary."""
    forbidden = set(TCGS)
    if package not in {"account", "events", "images"}:
        forbidden.add("clients")

    root     = ROOT / package
    modules  = (
        sorted(root.rglob("*.py"))
        if root.is_dir()
        else [root.with_suffix(".py")]
    )
    reaching = []
    for module in modules:
        path    = module.relative_to(ROOT)
        targets = _runtime_dependencies(module.read_text(encoding="utf-8"), path)
        for target in targets:
            if target in forbidden:
                reaching.append(f"{path.as_posix()} -> scrydex.{target}")
    assert not reaching, reaching


def test_vision_game_dependencies() -> None:
    """Limit the vision union to its four runtime game imports."""
    path    = Path("vision/supertype.py")
    targets = _runtime_dependencies((ROOT / path).read_text(encoding="utf-8"), path)
    assert sorted(t for t in targets if t in TCGS) == [
        "lorcana", "mtg", "pokemon", "riftbound",
    ], path
