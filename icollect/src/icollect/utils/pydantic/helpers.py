from __future__ import annotations
import os

from errors import (
    MissingEnvironmentVariable,
)


__all__ = (
    "require_env",
)

    
def require_env(var: str) -> str:
    """
    Fetch a required environment variable, or raise if unset.

    Parameters
    ----------
    var : str
        The environment variable's name.

    Returns
    -------
    str
        The variable's value.

    Raises
    ------
    MissingEnvironmentVariable
        If the variable isn't set, or is set to an empty string.
    """
    value = os.environ.get(var)
    if not value:
        raise MissingEnvironmentVariable(var)
    return value