"""Holds the authentication contract and the three built-in schemes.

An auth object applies credentials to a request and nothing else. It does
not decide what an authenticated caller may do, which is the API's
business, and it never follows a request past the origin it was
configured for.
"""
from .base import Auth
from .renewable import RenewableAuth
from .expiring import ExpiringAuth
from .none import NoAuth
from .bearer import BearerAuth
from .api_key import ApiKeyAuth
from .basic import BasicAuth


__all__ = (
    "RenewableAuth",
    "ExpiringAuth",
    "ApiKeyAuth",
    "BearerAuth",
    "BasicAuth",
    "NoAuth",
    "Auth",
)
