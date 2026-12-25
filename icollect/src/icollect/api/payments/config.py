from __future__ import annotations

from pydantic import (
    model_validator,
    BaseModel,
    Field,
)

from lib.enums import Currency


__all__ = (
    "CooldownsConfig",
    "PaymentsAPIConfig",
)


class CooldownsConfig(BaseModel):
    """
    The two windows a payment has to clear before it is allowed.

    Both are enforced on the sender; a player may receive payments as
    fast as other players can send them.

    Attributes
    ----------
    global_seconds : `float`
        Seconds a sender waits between payments of any kind. Zero
        removes the window.
    player_seconds : `float`
        Seconds a sender waits between payments to the same recipient.
        Zero removes the window.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    global_seconds: float = Field(ge=0)
    player_seconds: float = Field(ge=0)


class PaymentsAPIConfig(BaseModel):
    """
    The transfer rules the API reads.

    `transferable` is a whitelist: a currency added to `Currency`
    later cannot be sent until it is named here. `min_level` is read
    live on every transfer rather than granted as an `Unlock`, so
    moving it opens and closes payments for everyone at once.

    Whether this client offers `/pay` at all is not here; that switch
    is `DiscordConfig.payments`.

    Attributes
    ----------
    transferable : `list[Currency]`
        The currencies a player may send, in display order. At least
        one.
    min_amount : `int`
        The smallest transfer allowed, at least one.
    max_amount : `int`
        The largest transfer allowed in one command. At least
        `min_amount`.
    min_level : `int`
        The level a sender has to reach before they may pay anybody.
        At least one, which is every registered player.
    cooldowns : `CooldownsConfig`
        The windows a sender has to clear.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    transferable: list[Currency] = Field(min_length=1)
    min_amount:   int = Field(ge=1)
    max_amount:   int = Field(ge=1)
    min_level:    int = Field(ge=1)
    cooldowns:    CooldownsConfig

    # ── Validation ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def _check_bounds(self) -> PaymentsAPIConfig:
        """
        Reject a maximum below the minimum.

        Both fields validate independently, so a swapped pair would
        otherwise pass and leave every amount out of range.

        Raises
        ------
        `ValueError`
            If `max_amount` is below `min_amount`.
        """
        if self.max_amount < self.min_amount:
            raise ValueError(
                f"max_amount ({self.max_amount}) is below "
                f"min_amount ({self.min_amount})",
            )
        return self
