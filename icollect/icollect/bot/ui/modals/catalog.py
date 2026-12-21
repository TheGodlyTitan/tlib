from __future__ import annotations
from typing import TYPE_CHECKING
from functools import reduce
from operator import or_

from discord import (
    CheckboxGroupOption,
    TextStyle,
    ui,
)

from lib.enums import (
    CardSupertype,
    CardEnergy,
)

# Runtime rather than deferred: `RefineModal` names it in its base list,
# which is evaluated on import and sees none of the guarded names.
from api.content import CardQuery

from .generics import CallbackModal
from .helpers import (
    supertype_options,
    energy_options,
    whole_number,
)

if TYPE_CHECKING:
    from ..types import ItemCallback
    from bot.icons import IconRegistry


__all__ = (
    "RefineModal",
)

SECRETS_ONLY = "secrets_only"


class RefineModal(CallbackModal[CardQuery | None], title="Refine Search"):
    """
    Narrows a search without starting a new command.

    Opens pre-filled with the query currently in effect and submits a new
    one, so refining is additive from the user's point of view: they change
    the part they got wrong and keep the rest. An emptied field clears that
    filter rather than leaving the old value in place — which is what makes
    this able to widen a search as well as narrow it.

    Every field here is one Discord can render in a modal: free text,
    a select of a manageable size, and a checkbox. Rarity and artist are
    not, because the catalog has more of each than a select can hold — those
    stay on the command, where autocomplete handles them.
    """

    name = ui.Label(
        text        = "Name",
        description = "Part of a card name. Leave blank for any.",
        component   = ui.TextInput(
            custom_id  = "name_input",
            style      = TextStyle.short,
            required   = False,
            max_length = 100,
        ),
    )

    pokedex = ui.Label(
        text        = "Pokédex Number",
        description = "A single number. Leave blank for any.",
        component   = ui.TextInput(
            custom_id  = "pokedex_input",
            style      = TextStyle.short,
            required   = False,
            max_length = 4,
        ),
    )

    supertype_filter = ui.Label(
        text      = "Supertype",
        component = ui.Select(
            custom_id   = "supertype_select",
            placeholder = "Any supertype...",
            min_values  = 0,
            max_values  = 1,
            required    = False,
            options     = [],
        ),
    )

    energy_filter = ui.Label(
        text      = "Pokémon Type",
        component = ui.Select(
            custom_id   = "energy_select",
            placeholder = "Any type...",
            min_values  = 0,
            max_values  = len(CardEnergy),
            required    = False,
            options     = [],
        ),
    )

    contents = ui.Label(
        text      = "Contents",
        component = ui.CheckboxGroup(
            custom_id = "contents_select",
            required  = False,
            options   = [
                CheckboxGroupOption(
                    label       = "Secrets only",
                    value       = SECRETS_ONLY,
                    description = "Only cards numbered beyond the set total",
                ),
            ],
        ),
    )

    def __init__(
        self,
        icons:     IconRegistry,
        query:     CardQuery,
        on_submit: ItemCallback[CardQuery | None],
    ) -> None:
        super().__init__(on_submit)

        self._icons = icons
        self._query = query

        self._setup_text()
        self._setup_supertype_filter()
        self._setup_energy_filter()
        self._setup_contents()

    # ── Setup ─────────────────────────────────────────────────────────────────

    def _setup_text(self) -> None:
        self.name.component.default = self._query.name or ""
        self.pokedex.component.default = (
            str(self._query.pokedex) if self._query.pokedex is not None else ""
        )

    def _setup_supertype_filter(self) -> None:
        active = self._query.supertype
        self.supertype_filter.component.options = supertype_options(
            self._icons,
            active = (active,) if active is not None else (),
        )

    def _setup_energy_filter(self) -> None:
        self.energy_filter.component.options = energy_options(
            self._icons,
            active = self._query.energy or CardEnergy.NONE,
        )

    def _setup_contents(self) -> None:
        for option in self.contents.component.options:
            if option.value == SECRETS_ONLY:
                option.default = self._query.secret is True

    # ── Submit ────────────────────────────────────────────────────────────────

    def _read(self) -> CardQuery:
        supertypes = self.supertype_filter.component.values
        energies   = self.energy_filter.component.values
        contents   = self.contents.component.values

        # A typo in the Pokédex field clears that filter rather than
        # failing the interaction: the user sees an unfiltered result
        # and can refine again, which is recoverable.
        return self._query.narrowed(
            name      = self.name.component.value.strip() or None,
            pokedex   = whole_number(self.pokedex.component.value),
            supertype = CardSupertype[supertypes[0]] if supertypes else None,
            energy    = reduce(
                or_,
                (CardEnergy[value] for value in energies),
                CardEnergy.NONE,
            ) or None,
            # Unticked means "do not filter", not "exclude secrets".
            secret    = True if SECRETS_ONLY in contents else None,
        )
