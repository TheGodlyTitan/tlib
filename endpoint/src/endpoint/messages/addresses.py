from __future__ import annotations
from typing import TYPE_CHECKING
import re

from endpoint.errors import (
    RequestValidationError,
    DefinitionError,
)

from .origins import (
    USER_INFORMATION,
    hide_credentials,
)
from .template import PathTemplate, check_query

if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = (
    "fill_address",
    "is_complete",
)


def is_complete(url: str) -> bool:
    """Return whether `url` names its own scheme and host."""
    return url.lower().startswith(("http://", "https://"))


def fill_address(
    prefix: PathTemplate,
    path:   str,
    bound:  Mapping[str, object],
    values: Mapping[str, object],
) -> str:
    """Return one path beneath `prefix`, or a complete URL, filled in.

    A complete URL is not joined to `prefix`. Only what comes before the
    query may hold placeholders, and the rest is returned as given.

    Parameters
    ----------
    bound
        Values a component or client holds. One nothing names is ignored.
    values
        Values given for this path, winning over `bound`.

    Raises
    ------
    `DefinitionError`
        If the path is malformed, repeats a placeholder, or shares one with
        `prefix`, or if a relative path has one in its query or fragment.
    `RequestValidationError`
        If `values` names no placeholder of the path, or a placeholder has
        no value.
    """
    start = re.search("[?#]", path)
    at    = len(path) if start is None else start.start()
    try:
        filled = _fill_path(prefix, path[:at], path, bound, values)
    except (DefinitionError, RequestValidationError) as exc:
        credentials = USER_INFORMATION.match(path)
        if credentials is None or credentials.end() <= at:
            raise
        # The cut fell inside the password, so the text shows part of it.
        raise type(exc)(
            f"path {hide_credentials(path)!r} cannot be filled in; "
            f"percent-encode its user name and password",
        ) from None
    return filled + path[at:]


def _fill_path(
    prefix:  PathTemplate,
    address: str,
    path:    str,
    bound:   Mapping[str, object],
    values:  Mapping[str, object],
) -> str:
    """Return `address`, the part of `path` before its query, filled in."""
    if is_complete(address):
        names    = PathTemplate.parse(address).params  # for its checks
        template = PathTemplate(address, names)
    else:
        check_query(path)  # `parse` is given only the address
        template = prefix.join(PathTemplate.parse(address))

    unknown = sorted(values.keys() - template.params)
    if unknown:
        listed   = ", ".join(unknown)
        declared = ", ".join(sorted(template.params)) or "none"
        raise RequestValidationError(
            f"path {hide_credentials(template.template)!r} has no "
            f"placeholder(s) {listed}; it declares: {declared}",
        )
    return template.render({**bound, **values})
