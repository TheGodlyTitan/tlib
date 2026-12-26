from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from scrydex.account import Feature
from scrydex.errors import ConfigError
from scrydex.lib import PriceType

from .dispatcher import EventDispatcher
from .ready_event import ReadyEvent
from .receiver import WebhookReceiver
from .updates import PopulationUpdate, PriceUpdate

if TYPE_CHECKING:
    from scrydex.config import WebhookConfig
    from scrydex.lib import TCG
    from scrydex.storage import ScrydexStorage
    from .event import Event


__all__ = (
    "EventHub",
)


LOG = logging.getLogger(__name__)


class EventHub:
    """A client's side of webhooks: the listener, the handlers and the rows.

    Parameters
    ----------
    config : `WebhookConfig` | `None`
        The listener's settings. Without them, handlers can be registered
        and events dispatched, but nothing received.
    tcg : `TCG` | `None`
        The one game the client is for.

    Attributes
    ----------
    handlers : `EventDispatcher`
        The registered handlers.
    """

    def __init__(
        self,
        config:  WebhookConfig | None,
        storage: ScrydexStorage,
        tcg:     TCG | None = None,
    ) -> None:
        self._config  = config
        self._storage = storage
        self._receiver: WebhookReceiver | None = None
        self.handlers = EventDispatcher(tcg)

    @property
    def receiver(self) -> WebhookReceiver:
        """The receiver, made when first needed.

        Raises
        ------
        `ConfigError`
            If the configuration has no webhook section with a secret.
        """
        if self._receiver is None:
            secret = self._config and self._config.secret
            if self._config is None or not secret:
                raise ConfigError(
                    "a webhook section with a secret is required to "
                    "receive events: pass webhook={\"secret\": ...} to "
                    "ScrydexConfig or set SCRYDEX_WEBHOOK_SECRET in the "
                    "environment or a local .env file",
                )
            self._receiver = WebhookReceiver(
                secret.get_secret_value(),
                self._config.path,
                self.handlers.dispatch,
                # Before the answer: an event that cannot be marked has to
                # be delivered again.
                self.mark,
            )
        return self._receiver

    async def mark(self, event: Event) -> None:
        """Mark what an event changed as stale."""
        feature       = stale_feature(event)
        expansion_ids = getattr(event, "expansion_ids", [])
        if feature is not None and event.tcg is not None and expansion_ids:
            await self._storage.mark_stale(event.tcg, expansion_ids, feature)

    async def dispatch(self, event: Event) -> None:
        """Mark what an event changed as stale, then call its handlers."""
        await self.mark(event)
        await self.handlers.dispatch(event)

    async def serve(self) -> None:
        """Listen until cancelled, saying first that the client is ready."""
        receiver, config = self.receiver, self._config
        assert config is not None
        if not len(self.handlers):
            LOG.warning(
                "no event handlers are registered, so deliveries will only "
                "mark stored data as stale",
            )
        ready = ReadyEvent(id="ready", name="ready")
        await receiver.serve(
            config.host, config.port, lambda: self.handlers.dispatch(ready),
        )


def stale_feature(event: Event) -> Feature | None:
    """Return which stored data an event says has changed."""
    match event:
        case PriceUpdate(type=PriceType.RAW):
            return Feature.RAW_PRICES
        case PriceUpdate(type=PriceType.GRADED):
            return Feature.GRADED_PRICES
        case PopulationUpdate():
            return Feature.POP_REPORTS
    return None
