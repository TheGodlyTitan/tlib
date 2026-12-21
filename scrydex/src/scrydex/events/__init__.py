"""Webhook events: what Scrydex pushes, and what runs when it arrives.

Three layers, and a caller usually touches only the first: the events a
handler is typed against, the dispatcher holding the handlers and their
order, and the receiver that proves a delivery is genuine and answers
it.

The client is the surface over all three, so importing from here is for
typing a handler's parameter and for the framework case, where
`BaseClient.parse` and `BaseClient.dispatch` are used directly.

A client with no API session has no account to receive for, so it has
no events.
"""
from .models import *
from .dispatch import *
from .receiver import *


__all__ = (
    "Event",
    "PriceUpdate",
    "PopulationUpdate",
    "UnknownEvent",
    "ReadyEvent",
    "EVENT_NAMES",
    "parse_event",
    "EventDispatcher",
    "WebhookReceiver",
    "SIGNATURE_HEADER",
)
