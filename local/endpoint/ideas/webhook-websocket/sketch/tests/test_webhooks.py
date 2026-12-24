from __future__ import annotations
from dataclasses import dataclass
import hashlib
import hmac
import time

import pytest

from endpoint import ConfigurationError, StdlibAdapter
from endpoint.ext.webhooks import (
    TimestampedSignature,
    StandardSignature,
    SignatureError,
    Webhook,
)


SENT   = 1614265330
SECRET = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw"
BODY   = b'{"test": 2432232314}'

# Made with the `standardwebhooks` package, not with this code.
STANDARD = {
    "Webhook-Id":        "msg_p5jXN8AQM9LWM0D4loKWxJek",
    "Webhook-Timestamp": str(SENT),
    "Webhook-Signature": "v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE=",
}


@dataclass
class Event:
    test: int


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    monkeypatch.setattr(time, "time", lambda: SENT + 10.0)


def stamped(secret=SECRET, sent=SENT, body=BODY):
    signed = f"{sent}.".encode() + body
    digest = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return f"t={sent},v1={digest}"


def test_a_genuine_delivery_becomes_a_model():
    hook = Webhook(StandardSignature(SECRET), StdlibAdapter())
    assert hook.parse(BODY, STANDARD, Event) == Event(2432232314)

    hook = Webhook(TimestampedSignature("X-Signature", SECRET), StdlibAdapter())
    assert hook.parse(BODY, {"x-signature": stamped()}, Event).test


def test_a_secret_can_be_rotated():
    StandardSignature("whsec_b2xk", SECRET).verify(BODY, STANDARD)

    # A header may carry one v1 per live secret, in either order.
    old, new = stamped("old"), stamped("new")
    both     = old + new[new.index(","):]
    for secret in ("old", "new"):
        TimestampedSignature("sig", secret).verify(BODY, {"sig": both})


@pytest.mark.parametrize("header", [
    "", "t=,v1=", "nonsense", stamped("wrong"), stamped(sent=SENT - 400),
    stamped(sent=SENT + 400), stamped(body=b"{}"), stamped() + "\u00e9",
    f"t={SENT}", "t=nan,v1=00", "t=" + "9" * 400 + ",v1=00",
])
def test_anything_else_is_refused_before_it_is_decoded(header):
    class Unreachable:
        def decode(self, content, target):
            raise AssertionError("an unproved body was decoded")

    hook = Webhook(TimestampedSignature("sig", SECRET), Unreachable())
    with pytest.raises(SignatureError) as caught:
        hook.parse(BODY, {"sig": header}, Event)
    assert SECRET not in str(caught.value)


@pytest.mark.parametrize("change", [
    {"Webhook-Id": "msg_other"},
    {"Webhook-Timestamp": str(SENT + 1)},
    {"Webhook-Signature": "v1,\u00e9 v2,AAAA"},
    {"Webhook-Signature": ""},
])
def test_a_changed_standard_header_is_refused(change):
    with pytest.raises(SignatureError):
        StandardSignature(SECRET).verify(BODY, {**STANDARD, **change})


@pytest.mark.parametrize("make", [
    lambda: StandardSignature(),
    lambda: StandardSignature("whsec_"),
    lambda: StandardSignature("not base64!"),
    lambda: TimestampedSignature("sig"),
    lambda: TimestampedSignature("sig", ""),
])
def test_a_secret_that_protects_nothing_is_refused(make):
    with pytest.raises(ConfigurationError):
        make()
