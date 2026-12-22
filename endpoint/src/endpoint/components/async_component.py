from __future__ import annotations
from typing import TYPE_CHECKING, cast
from dataclasses import replace

from endpoint.messages import JSON_MEDIA
from endpoint.engine import (
    decode_result,
    direct_call,
    run_async,
)

from .base import BaseComponent

if TYPE_CHECKING:
    from collections.abc import Mapping
    from endpoint.messages import RequestOptions


__all__ = (
    "AsyncComponent",
)


class AsyncComponent(BaseComponent):
    """A component whose operations are awaited."""

    async def request[T](
        self,
        method:      str,
        path:        str,
        response:    type[T],
        path_params: Mapping[str, object] | None = None,
        params:      Mapping[str, object] | None = None,
        headers:     Mapping[str, str] | None    = None,
        body:        object                      = None,
        media_type:  str                         = JSON_MEDIA,
        options:     RequestOptions | None       = None,
    ) -> T:
        """Send one request no operation declares, beneath this component.

        For a call decided at run time, or an endpoint not yet declared.
        It gets the same credentials, retries, error map and codecs a
        declared operation does.

        Parameters
        ----------
        path
            Relative to this component, with ``{placeholders}``.
        response
            What to decode the body into, as a return annotation would
            name it.
        path_params
            Values for placeholders `bind` has not filled.
        params
            Query parameters. A `None` value is omitted.

        Examples
        --------
        .. code-block:: python

            await self.request("GET", "/{id}", Item, {"id": 1})
        """
        runtime = self.require_runtime()
        url     = self.url_for(path, path_params or {})
        host    = self.declared_host()
        scoped  = runtime if host is None else replace(runtime, base_url=host)
        errors  = self.merged_errors()
        call    = direct_call(
            scoped, method, url, response, params, headers, body, media_type,
            options, self.sends_auth(), errors,
        )
        reply   = await run_async(scoped, call)
        return cast("T", decode_result(scoped, reply, response, errors))
