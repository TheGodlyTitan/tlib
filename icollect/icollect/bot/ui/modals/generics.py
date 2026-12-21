from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    cast,
)

from discord import ui

from bot.handler import resolve_response_embed
from bot.utils import respond

if TYPE_CHECKING:
    from discord import Interaction
    from bot.client import BotClient
    from ..types import ItemCallback


__all__ = (
    "CallbackModal",
    "BaseModal",
)


class BaseModal(ui.Modal):
    """
    Base for every modal in the project.

    Holds the one thing `ui.Modal` leaves to the application and no
    modal here supplied: an answer to a submission that raises.

    Declares no fields, deliberately. `Modal.__init_subclass__` walks
    `reversed(cls.__mro__)`, so a field on a base is ordered ahead of
    every field a subclass declares and no subclass can move it back.
    A method carries no such ordering, which is what lets this sit
    under both `CallbackModal` and the three modals whose callbacks
    take more than one payload and so cannot use it.
    """

    # ── Failures ──────────────────────────────────────────────────────────────

    async def on_error(
        self,
        interaction: Interaction,
        error:       Exception,
    ) -> None:
        """
        Answer a failed submission with the embed that explains it.

        `Modal.on_error` logs and returns, which leaves the submission
        unanswered and the player looking at "This interaction failed".
        The same resolver the commands and the views use words it
        instead. A refusal that already answered comes back as None and
        is left alone.

        Parameters
        ----------
        interaction : `Interaction`
            The submission that failed.
        error : `Exception`
            What the field reading or the callback raised.
        """
        client = cast("BotClient", interaction.client)
        embed  = resolve_response_embed(interaction, error, client.icons)

        if embed is not None:
            await respond(interaction, embed=embed)


class CallbackModal[T](BaseModal):
    """
    Base for a modal that reports one payload and navigates nothing.

    Every modal in the project was the same four lines: stash the
    callback, pass nothing up, read the fields on submit, and hand what
    was read to whoever opened it. Only the reading differed, so only
    the reading is left to a subclass: supply `_read` and nothing else.

    The same contract the selects keep, for the same reason. A modal
    reports and never navigates, which is what lets one serve a page
    and a command that do different things with the same answer.

    The fields stay in the subclass
    -------------------------------
    `Modal.__init_subclass__` collects class-level items by walking
    `reversed(cls.__mro__)`, so a field declared on a base is ordered
    ahead of every field declared on a subclass, and re-declaring it
    below only replaces it in place. On a modal where order carries
    meaning — a confirmation belongs under the choice it confirms, not
    over it — a base owning the field puts it in the wrong place and no
    subclass can move it back.

    So this base holds no fields. A field two modals share is built by
    a helper each calls at class level, which keeps the declaration
    where it reads and the order where its author put it.

    A `None` payload is reported, not swallowed
    -------------------------------------------
    A modal cannot reject a value and reopen itself, so several of
    these resolve an unusable field to `None` and let the page say what
    was wrong. `on_submit` passes back whatever `_read` returned; a
    base that dropped `None` would turn a reportable typo into an
    interaction that answers nothing.

    Parameters
    ----------
    on_submit : `ItemCallback[T]`
        Called with the interaction and what `_read` returned.
    """

    def __init__(self, on_submit: ItemCallback[T]) -> None:
        super().__init__()
        self._on_submit = on_submit

    def _read(self) -> T:
        """
        Read the submitted fields into the payload to report.

        Returns
        -------
        `T`
            What was typed or picked. A subclass that cannot parse a
            field returns `None` as part of `T` rather than raising,
            because `Modal.on_error` is not the cog's handler and a
            refusal raised here renders as an internal error.
        """
        raise NotImplementedError

    async def on_submit(self, interaction: Interaction) -> None:
        """Hand what was read to whoever opened the modal."""
        await self._on_submit(interaction, self._read())


# `Modal.__init_subclass__` never calls `super().__init_subclass__()`, so
# `Generic.__init_subclass__` does not run and `__parameters__` is left
# unset — which is what subscripting a generic class reads. Assigning it
# from the PEP 695 type params is what lets a subclass write
# `CallbackModal[int]` at all; without this the base list raises
# `AttributeError` at import. Harmless if discord.py ever starts
# chaining, since it would set the same value.
CallbackModal.__parameters__ = CallbackModal.__type_params__
