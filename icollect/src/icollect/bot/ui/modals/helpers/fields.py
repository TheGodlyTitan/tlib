from __future__ import annotations

from discord import (
    TextStyle,
    ui,
)

from .values import CONFIRMATION


__all__ = (
    "confirm_field",
)


def confirm_field(
    description: str | None = None,
    /,
    word:        str        = CONFIRMATION,
) -> ui.Label:
    """
    Build the typed-word confirmation a modal asks for.

    Called at class level, so the field reads where it is declared and
    orders where its author put it — which is why this is a helper and
    not something `CallbackModal` hands down. A caller whose wording
    depends on what is being deleted leaves the description off and
    writes it per instance; discord.py deepcopies a modal's items on
    construction, so that cannot leak into the next player's modal.

    The input is capped at the word's own length, so a near miss like
    "DELETED" cannot be typed in the first place.

    Parameters
    ----------
    description : `str` | `None`
        The sub-label under the field, naming the consequence. `None`
        leaves it to be set per instance.
    word : `str`
        The word to type. Defaults to `CONFIRMATION`, the word a
        deletion asks for; a modal that is not a deletion names its own.

    Returns
    -------
    `ui.Label`
        The labelled field, ready to assign in a class body.
    """
    return ui.Label(
        text        = "Confirmation",
        description = description,
        component   = ui.TextInput(
            custom_id   = "confirm_input",
            style       = TextStyle.short,
            required    = True,
            max_length  = len(word),
            placeholder = word,
        ),
    )
