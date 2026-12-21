from __future__ import annotations
from typing import TYPE_CHECKING, Literal
from dataclasses import dataclass
from pathlib import Path
from enum import Enum
import logging
import yaml

from discord import Emoji

from lib.enums import (
    CardRarity,
    CardSupertype,
    CardEnergy,
    CopyGrade,
    SeriesCategory,
    SeriesEra,
    ExpansionType,
    Currency,
    PokeBall,
)

from ..errors import IconError
from .coverage import IconCoverage

if TYPE_CHECKING:
    from bot.client import BotClient
    from lib.enums import CardSubtypes


__all__ = (
    "IconRegistry",
)


LOG = logging.getLogger(__name__)



@dataclass(frozen=True, slots=True)
class _Registration:
    """One `IconRegistry.register()` call, replayed on every load."""

    enum_cls: type[Enum]
    path:     Path
    section:  str | None
    coverage: Literal["exhaustive", "opt_in"]


class IconRegistry:
    """
    Shared emoji registry. Loaded once at bot startup, and reloadable
    live from the admin panel (`OperationsService.rebuild_icons`).

    Two kinds of icon live here. A closed, enum-backed domain (card
    rarity, Poké Ball, ...) is registered with `register()` and read back
    through a typed getter — `get_rarity()`, `get_pokeball()` — keyed by
    the enum member itself, never a string. Anything with no closed
    membership (a generic UI icon) lives in one flat free-text store,
    read through `get_ui()`.

    Registering a domain
    ---------------------
    `register(EnumClass, path=..., coverage=...)` records what to load;
    nothing is read until `load()` runs. `coverage="exhaustive"` (the
    default) expects every member to resolve and reports — or, under
    `IconsConfig.on_missing == "raise"`, fails the load on — any that
    don't (Case B, see `IconCoverage`). `coverage="opt_in"` expects
    nothing: a member not listed is simply not part of the domain, not a
    gap. `CardSubtypes` is the motivating case — most of its members have
    no icon and never will — but no subtype is registered yet; the mode
    exists ahead of a priority-ordered use for it in `get_card()`.

    An extension with its own closed enum registers it from its own
    `setup(bot)`, the same place it already registers its cog, and never
    needs `bot/icons.py` or `config/icons/` to change:

        bot.icons.register(AchievementTier, path=Path(__file__).parent / "icons.yml")

    Reloading
    ---------
    `load()` builds every store into local variables and only replaces
    `self._store` / `self._enums` once every registration has resolved,
    so a reload that fails partway leaves the previous, consistent set
    serving. `OperationsService.rebuild_catalog` applies the same
    discipline to the catalog and the pools. Registrations
    themselves are recorded on the instance and replayed on every call,
    since a reload has no other way to learn what an extension's
    long-finished `setup()` already registered.
    """

    def __init__(self, bot: BotClient) -> None:
        self._bot    = bot
        self._config = bot.config.icons

        self._store:       dict[str, Emoji] = {}
        self._count_store: dict[str, int]   = {}
        self._fallback:    Emoji | None     = None

        self._enums:        dict[type[Enum], dict[Enum, Emoji]] = {}
        self._enum_counts:  dict[type[Enum], dict[Enum, int]]   = {}
        self._coverage = IconCoverage()

        self._registrations: list[_Registration] = []

    # ── Registration ──────────────────────────────────────────────────────────

    def register(
        self,
        enum_cls: type[Enum],
        *,
        path:     Path,
        section:  str | None = None,
        coverage: Literal["exhaustive", "opt_in"] = "exhaustive",
    ) -> None:
        """
        Record an enum domain to be loaded from a YAML file.

        Recording only; the file is read on the next `load()`.

        Parameters
        ----------
        enum_cls : `type[Enum]`
            The enum whose members this domain's icons key by.
        path : `Path`
            The YAML file to load it from.
        section : `str` | `None`
            A top-level key within `path` holding this domain's mapping,
            for a file shared by several domains (`enums.yml`). `None`
            when the whole file is this one domain's mapping, the normal
            case for an extension's own file.
        coverage : `Literal["exhaustive", "opt_in"]`
            `"exhaustive"` expects every member to resolve. `"opt_in"`
            expects nothing; an unlisted member is not part of the
            domain.
        """
        self._registrations.append(_Registration(enum_cls, path, section, coverage))

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def load(self) -> None:
        """
        Load every free-text namespace and every registered enum domain.

        Builds entirely into local variables first; `self`'s stores are
        only replaced once everything has resolved, so a failed reload
        leaves the previous icons serving.

        Raises
        ------
        `IconError`
            If the icon directory or the fallback emoji is missing, the
            application emoji fetch fails, or an `"exhaustive"` domain is
            missing a member under `IconsConfig.on_missing == "raise"`.
        """
        path = self._config.path
        if not path.exists():
            raise IconError(f"Icon data directory not found: {path}")

        LOG.debug("Loading icons from %s", path)

        try:
            all_emojis = await self._bot.fetch_application_emojis()
        except Exception as e:
            LOG.exception("Failed to fetch application emojis")
            raise IconError("Failed to fetch application emojis") from e

        by_id: dict[int, Emoji] = {emoji.id: emoji for emoji in all_emojis}
        LOG.debug("Fetched %d application emoji(s)", len(by_id))

        fallback = self._resolve(by_id, self._config.fallback_id, "fallback")

        store:       dict[str, Emoji] = {"fallback": fallback}
        count_store: dict[str, int]   = {"fallback": 1}
        for file in sorted(path.glob("*.yml")):
            if file.stem == "enums":
                continue
            self._load_namespace(file, by_id, store, count_store)

        enums:        dict[type[Enum], dict[Enum, Emoji]] = {}
        enum_counts:  dict[type[Enum], dict[Enum, int]]   = {}
        placeholders: dict[type[Enum], tuple[Enum, ...]]  = {}
        missing:      dict[type[Enum], tuple[Enum, ...]]  = {}

        for reg in self._registrations:
            members, counts, domain_placeholders, domain_missing = self._load_enum(
                reg, by_id, fallback,
            )
            enums[reg.enum_cls]       = members
            enum_counts[reg.enum_cls] = counts

            if domain_placeholders:
                placeholders[reg.enum_cls] = domain_placeholders

            if domain_missing:
                if reg.coverage == "exhaustive" and self._config.on_missing == "raise":
                    raise IconError(
                        f"{reg.enum_cls.__name__} has no icon for: "
                        + ", ".join(member.name for member in domain_missing)
                    )
                missing[reg.enum_cls] = domain_missing

        self._store       = store
        self._count_store = count_store
        self._fallback     = fallback
        self._enums        = enums
        self._enum_counts  = enum_counts
        self._coverage      = IconCoverage(placeholders=placeholders, missing=missing)

        LOG.debug(
            "Loaded %d free-text icon(s) across %d enum domain(s) "
            "(%d placeholder(s), %d missing)",
            len(store), len(enums),
            self._coverage.placeholder_count, self._coverage.missing_count,
        )

        # Only an `"exhaustive"` domain records a missing member
        # (`_load_enum`), and `on_missing == "raise"` has already raised
        # above, so reaching here with a count means the mode is "warn".
        if missing:
            LOG.warning(
                "No icon entry for %d expected member(s) in %s.",
                self._coverage.missing_count,
                ", ".join(enum_cls.__name__ for enum_cls in missing),
            )

    def _load_namespace(
        self,
        path:        Path,
        by_id:       dict[int, Emoji],
        store:       dict[str, Emoji],
        count_store: dict[str, int],
    ) -> None:
        """Load a single free-text YAML file as a namespace keyed by its stem."""
        namespace = path.stem
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        LOG.debug("Loading icon namespace %r (%d entries)", namespace, len(data))
        for key, value in data.items():
            dotted = f"{namespace}.{key}"
            self._load_entry(by_id, dotted, value, store, count_store)

    def _load_entry(
        self,
        by_id:       dict[int, Emoji],
        key:         str,
        value:       object,
        store:       dict[str, Emoji],
        count_store: dict[str, int],
    ) -> None:
        """Resolve and store a single free-text icon entry."""
        fallback = store["fallback"]

        if value is None:
            store[key]       = fallback
            count_store[key] = 1

        elif isinstance(value, list):
            emoji_id = value[0]
            count    = value[1] if len(value) > 1 else 1
            try:
                store[key]       = self._resolve(by_id, int(emoji_id), key)
                count_store[key] = count
            except (TypeError, ValueError, IconError):
                LOG.warning("Invalid emoji ID for %r (value=%r) — using fallback", key, emoji_id)
                store[key]       = fallback
                count_store[key] = 1

        elif isinstance(value, int):
            try:
                store[key]       = self._resolve(by_id, value, key)
                count_store[key] = 1
            except (TypeError, ValueError, IconError):
                LOG.warning("Invalid emoji ID for %r (value=%r) — using fallback", key, value)
                store[key]       = fallback
                count_store[key] = 1

        else:
            LOG.warning("Unrecognised value type for %r (value=%r) — skipping", key, value)

    def _load_enum(
        self,
        reg:      _Registration,
        by_id:    dict[int, Emoji],
        fallback: Emoji,
    ) -> tuple[dict[Enum, Emoji], dict[Enum, int], tuple[Enum, ...], tuple[Enum, ...]]:
        """Load one registered enum domain, returning its icons and coverage."""
        with reg.path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        if reg.section is not None:
            data = data.get(reg.section) or {}

        members:      dict[Enum, Emoji] = {}
        counts:       dict[Enum, int]   = {}
        placeholders: list[Enum]        = []
        seen:         set[Enum]         = set()

        for key, value in data.items():
            try:
                member = reg.enum_cls[key.upper()]
            except KeyError:
                LOG.warning(
                    "Unknown %s member %r in %s — skipping",
                    reg.enum_cls.__name__, key, reg.path,
                )
                continue

            seen.add(member)
            emoji, count, resolved = self._resolve_member(by_id, value, fallback)
            members[member] = emoji
            counts[member]  = count
            if not resolved:
                placeholders.append(member)

        missing: list[Enum] = []
        if reg.coverage == "exhaustive":
            for member in reg.enum_cls:
                if member in seen:
                    continue
                members[member] = fallback
                counts[member]  = 1
                missing.append(member)

        return members, counts, tuple(placeholders), tuple(missing)

    @staticmethod
    def _resolve_member(
        by_id:    dict[int, Emoji],
        value:    object,
        fallback: Emoji,
    ) -> tuple[Emoji, int, bool]:
        """
        Resolve one enum-backed entry.

        Returns the emoji, its repeat count, and whether it actually
        resolved — `False` covers an explicit `null` and an id the
        Discord API no longer recognises alike, both Case A.
        """
        if value is None:
            return fallback, 1, False

        if isinstance(value, list):
            emoji_id, count = value[0], (value[1] if len(value) > 1 else 1)
        else:
            emoji_id, count = value, 1

        try:
            return by_id[int(emoji_id)], count, True
        except (TypeError, ValueError, KeyError):
            return fallback, 1, False

    @staticmethod
    def _resolve(by_id: dict[int, Emoji], emoji_id: int, context: str) -> Emoji:
        """
        Resolve an emoji ID to an Emoji object.

        Used only for the fallback emoji itself, which has no fallback of
        its own to fall back to.

        Raises
        ------
        `IconError`
            If `emoji_id` is not an int or is not found in the
            application emojis.
        """
        if not isinstance(emoji_id, int):
            raise IconError(f"Invalid emoji ID for {context!r}: {emoji_id!r} — must be int")
        try:
            return by_id[emoji_id]
        except KeyError:
            raise IconError(
                f"Emoji ID {emoji_id} for {context!r} not found in application emojis"
            )

    # ── Generic Lookup ────────────────────────────────────────────────────────

    def get(self, key: str) -> Emoji:
        """
        Fetch a free-text icon by its dotted path key.
        Returns the fallback if no icon is registered for the key.

        Examples:
            registry.get("ui.checkmark")
            registry.get("expansion.base1")
        """
        emoji = self._store.get(key)
        if emoji is None:
            LOG.debug("No icon for key %r — using fallback: %r", key, self._fallback)
            return self._fallback
        return emoji

    def get_ui(self, key: str) -> Emoji:
        """Fetch a free-text UI icon by key, from `ui.yml`."""
        return self.get(f"ui.{key}")

    def get_toggle(self, enabled: bool) -> Emoji:
        """
        Fetch the switch icon for an on/off state.

        Here rather than at either call site so a switch resolves the
        same pair wherever it is drawn. An embed row that said enabled
        beside a select option that said disabled would be the kind of
        disagreement an admin acts on.
        """
        return self.get_ui("toggle_on" if enabled else "toggle_off")

    def get_enum(self, member: Enum) -> Emoji:
        """
        Fetch the icon for any registered enum member directly.

        The typed getters below (`get_category()`, `get_pokeball()`, ...)
        are thin wrappers over this for the enums the core game owns. An
        extension's own registered enum has no typed getter and reads
        through this one instead — `register()` is the entire extension
        surface; a new domain never needs a new method here.
        """
        domain = self._enums.get(type(member))
        if domain is None:
            LOG.debug(
                "No registered domain for %r — using fallback",
                type(member).__name__,
            )
            return self._fallback
        return domain.get(member, self._fallback)

    # ── Typed Lookups ─────────────────────────────────────────────────────────
    # Thin wrappers over get_enum(), kept for the call-site clarity of
    # `icons.get_category(x)` over `icons.get_enum(x)`.

    def get_category(self, category: SeriesCategory) -> Emoji:
        """Fetch the emoji for a series category."""
        return self.get_enum(category)

    def get_expansion(self, expansion_id: str) -> Emoji:
        """Fetch the emoji for an expansion by its ID (e.g. 'base1')."""
        return self.get(f"expansion.{expansion_id}")

    def get_expansion_type(self, type: ExpansionType) -> Emoji:
        """Fetch the emoji for an expansion type."""
        return self.get_enum(type)

    def get_rarity(self, rarity: CardRarity) -> str:
        """
        Fetch the emoji string for a rarity, repeated by count.
        e.g. pkt_double_rare → '◆◆◆◆', tcg_rare_holo → '★'
        """
        emoji = self.get_enum(rarity)
        count = self._enum_counts.get(CardRarity, {}).get(rarity, 1)
        return str(emoji) * count

    def get_grade(self, grade: CopyGrade | None) -> Emoji:
        """
        Fetch the emoji for a copy's condition grade.

        Takes None as well as a member, because `CardCopy.grade` is
        nullable and most copies are ungraded. None reads as
        `CopyGrade.UNGRADED`, which has art of its own, so a caller never
        has to decide what an ungraded copy looks like.
        """
        return self.get_enum(CopyGrade.UNGRADED if grade is None else grade)

    def get_currency(self, currency: Currency) -> Emoji:
        """Fetch the emoji for a currency type."""
        return self.get_enum(currency)

    def get_mascot(self, series_id: str) -> Emoji:
        """Fetch the mascot emoji for a series by its ID (e.g. 'tcg-base')."""
        return self.get(f"mascot.{series_id}")

    def get_pokemon(self, pokemon: str) -> Emoji:
        """Fetch the emoji for a Pokémon by name."""
        return self.get(f"pokemon.{pokemon.lower()}")

    def get_pokeball(self, pokeball: PokeBall) -> Emoji:
        """Fetch the emoji for a Poké Ball type."""
        return self.get_enum(pokeball)

    def get_era(self, era: SeriesEra) -> Emoji:
        """Fetch the emoji for a series era."""
        return self.get_enum(era)

    def get_energy(self, energy: CardEnergy) -> Emoji:
        """Fetch the emoji for a single energy type."""
        return self.get_enum(energy)

    def get_supertype(self, supertype: CardSupertype) -> Emoji:
        """Fetch the icon for a supertype."""
        return self.get_enum(supertype)

    def get_card(
        self,
        supertype:  CardSupertype,
        energy:     CardEnergy,
        subtypes:   CardSubtypes,
    ) -> Emoji:
        """
        Fetch the representative icon for a card.

        Pokémon cards render their primary energy type. Multi-energy
        cards fall back to the supertype icon, since there is no single
        representative energy to show. Non-Pokémon cards (Trainer,
        Energy) render their supertype icon.

        `subtypes` is accepted and not yet read. It is reserved for a
        subtype badge (EX, GX, V, ...) that overrides the energy icon,
        registered as an `coverage="opt_in"` domain — most subtypes have
        no such icon and never will. Not wired up: there is no content
        using these subtypes yet, and the priority order between several
        simultaneously-set override subtypes is an open design question.
        """
        if not supertype.is_pokemon:
            return self.get_supertype(supertype)

        energy_types = list(energy)
        if len(energy_types) != 1:
            return self.get_supertype(supertype)

        return self.get_energy(energy_types[0])

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def fallback(self) -> Emoji | None:
        """The fallback emoji used when a lookup yields no result."""
        return self._fallback

    @property
    def total(self) -> int:
        """Total number of stored icons — free-text plus every enum domain."""
        return len(self._store) + sum(len(v) for v in self._enums.values())

    @property
    def coverage(self) -> IconCoverage:
        """What the last `load()` found missing or deferred, per domain."""
        return self._coverage
