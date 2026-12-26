"""What proves a delivery genuine, and what does not."""
from __future__ import annotations
from contextlib import nullcontext
from datetime import UTC, datetime
from functools import partial
import time

import pytest

from scrydex import ConfigError, WebhookSignatureError
from scrydex.events import WebhookReceiver
from scrydex.events.signature import verify_signature

from support.deliveries import SECRET, delivery, digest, sign


BODY   = delivery()
NOW    = str(int(time.time()))
DIGEST = digest(BODY, NOW)

verify = partial(verify_signature, SECRET.encode())


@pytest.mark.parametrize("header", [
    f"t={NOW},v1={DIGEST}",
    f"t={NOW}, v1={DIGEST}",
    f"v1={DIGEST},t={NOW}",
    f"t={NOW},v0=other,v1={DIGEST}",
    # SDK-06: while a secret is replaced, both can sign.
    f"t={NOW},v1={DIGEST},v1={"0" * 64}",
    f"t={NOW},v1={"0" * 64},v1={DIGEST}",
])
def test_a_genuine_delivery_passes(header: str):
    for name in ("X-Scrydex-Signature", "x-scrydex-signature"):
        verify(BODY, {"Host": "x", name: header})


@pytest.mark.parametrize("header", [
    "",
    "nonsense",
    f"t={NOW}",
    f"v1={DIGEST}",
    f"t={NOW},v1=",
    f"t=,v1={DIGEST}",
    f"t=soon,v1={digest(BODY, "soon")}",
    f"t={NOW},v1={"0" * 64}",
    f"t={NOW},v1={DIGEST.upper()}",
    f"t={NOW},t=1,v1={DIGEST}",
    # SDK-05: this raised `TypeError`.
    f"t={NOW},v1=é",
    f"t={NOW},v1=\udce9",
])
def test_a_malformed_or_wrong_signature_is_refused(header: str):
    with pytest.raises(WebhookSignatureError):
        verify(BODY, {"X-Scrydex-Signature": header})


@pytest.mark.parametrize("timestamp", ["nan", "inf", "-inf", "1", "9" * 12])
def test_a_time_that_is_not_now_is_refused(timestamp: str):
    # SDK-07: `nan` passed, and such a delivery never expires.
    header = f"t={timestamp},v1={digest(BODY, timestamp)}"
    with pytest.raises(WebhookSignatureError, match="tolerance"):
        verify(BODY, {"X-Scrydex-Signature": header})


@pytest.mark.parametrize("age, passes", [
    (290, True), (-290, True), (310, False), (-310, False),
])
def test_a_delivery_is_good_for_five_minutes(age: float, passes: bool):
    headers = sign(BODY, age=age)
    if passes:
        verify(BODY, headers)
    else:
        with pytest.raises(WebhookSignatureError, match="tolerance"):
            verify(BODY, headers)


def test_the_header_is_required():
    with pytest.raises(WebhookSignatureError, match="no x-scrydex-signature"):
        verify(BODY, {})


def test_one_changed_byte_is_refused():
    with pytest.raises(WebhookSignatureError, match="digest"):
        verify(BODY + b" ", sign(BODY))


def test_another_secret_is_refused():
    with pytest.raises(WebhookSignatureError, match="digest"):
        verify(BODY, sign(BODY, secret="whsec_other"))


def test_an_error_does_not_repeat_the_secret_or_the_digest():
    with pytest.raises(WebhookSignatureError) as caught:
        verify(BODY + b" ", sign(BODY))
    assert SECRET not in str(caught.value)
    assert digest(BODY + b" ", NOW) not in str(caught.value)


def test_an_empty_secret_is_refused():
    # SDK-16: anyone could sign with it.
    with pytest.raises(ConfigError):
        WebhookReceiver("", "/scrydex", None)


@pytest.mark.parametrize("header, reason", [
    # Right, but not under the one name that counts.
    (f"t={NOW},v0={DIGEST}", "not t="),
    (f"t={NOW},{DIGEST}", "not t="),
    (f"t={NOW},v1=", "not t="),
    (f"t={NOW},v0={DIGEST},v1={"0" * 64}", "does not match"),
])
def test_only_a_v1_digest_counts(header: str, reason: str):
    with pytest.raises(WebhookSignatureError, match=reason):
        verify(BODY, {"X-Scrydex-Signature": header})


@pytest.mark.parametrize("age, passes", [
    (300, True), (301, False), (-300, True), (-301, False),
])
def test_a_delivery_is_good_for_five_minutes_either_way(
    monkeypatch: pytest.MonkeyPatch, age: int, passes: bool,
):
    now = datetime.fromtimestamp(int(NOW), UTC)
    monkeypatch.setattr("scrydex.events.signature.utcnow", lambda: now)
    timestamp = str(int(NOW) - age)
    signature = f"t={timestamp},v1={digest(BODY, timestamp)}"
    with nullcontext() if passes else pytest.raises(WebhookSignatureError):
        verify(BODY, {"X-Scrydex-Signature": signature})
