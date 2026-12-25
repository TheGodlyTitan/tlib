"""Webhook deliveries, signed the way Scrydex signs them."""
from __future__ import annotations
from typing import Any
import hashlib
import hmac
import json
import time


__all__ = (
    "GRADED_PRICES",
    "POP_REPORTS",
    "RAW_PRICES",
    "SECRET",
    "delivery",
    "digest",
    "sign",
)


SECRET = "whsec_test_secret_not_a_real_one"

RAW_PRICES    = "pokemon.expansions.prices.raw_updated"
GRADED_PRICES = "pokemon.expansions.prices.graded_updated"
POP_REPORTS   = "pokemon.expansions.pop_reports.updated"


def delivery(
    name: str = RAW_PRICES, *expansion_ids: str, id: str = "evt_1", **data: Any,
) -> bytes:
    """Return a delivery's body."""
    data = {"expansion_ids": list(expansion_ids), **data}
    return json.dumps({"id": id, "name": name, "data": data}).encode()


def digest(body: bytes, timestamp: str, secret: str = SECRET) -> str:
    """Return the digest Scrydex signs a body with."""
    signed = timestamp.encode() + b"." + body
    return hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()


def sign(body: bytes, *, secret: str = SECRET, age: float = 0) -> dict[str, str]:
    """Return the headers of a body signed `age` seconds ago."""
    timestamp = str(int(time.time() - age))
    signature = digest(body, timestamp, secret)
    return {"X-Scrydex-Signature": f"t={timestamp},v1={signature}"}
