"""
Sketch improvements to endpoint.components.async_component.py

- Single import per line
- Removed alignment of defaults, as its alright aligned by typing
- Separated each overload and the implementation with a blank line. 
  Each signature is substantial enough to warrant visual separation.
"""
from __future__ import annotations
from typing import (
    TYPE_CHECKING, 
    overload,
)

from endpoint.messages import JSON_MEDIA

from endpoint.engine import (
    decode_result,
    run_async,
)

from endpoint.components.base import BaseComponent

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    from endpoint.messages import RequestOptions


__all__ = (
    "AsyncComponent",
)


class AsyncComponent(BaseComponent):
    """A component whose operations are awaited."""

    @overload
    async def request[T](
        self,
        method:      str,
        path:        str,
        response:    type[T],
        path_params: Mapping[str, object] | None = None,
        params:      Mapping[str, object] | None = None,
        headers:     Mapping[str, str | None] | None = None,
        body:        object = None,
        media_type:  str = JSON_MEDIA,
        options:     RequestOptions | None = None,
    ) -> T: ...
    
    @overload
    async def request(
        self,
        method:      str,
        path:        str,
        response:    Any,
        path_params: Mapping[str, object] | None = None,
        params:      Mapping[str, object] | None = None,
        headers:     Mapping[str, str | None] | None = None,
        body:        object = None,
        media_type:  str = JSON_MEDIA,
        options:     RequestOptions | None = None,
    ) -> Any: ...
    
    async def request(
        self,
        method:      str,
        path:        str,
        response:    Any,
        path_params: Mapping[str, object] | None = None,
        params:      Mapping[str, object] | None = None,
        headers:     Mapping[str, str | None] | None = None,
        body:        object = None,
        media_type:  str = JSON_MEDIA,
        options:     RequestOptions | None = None,
    ) -> Any:
        """Send one request no operation declares, beneath this component.

        For a call decided at run time, or an endpoint not yet declared.
        It gets the same credentials, retries, error map and codecs a
        declared operation does.

        Parameters
        ----------
        path
            Relative to this component, with ``{placeholders}``, or a
            complete URL. One on another origin is sent without credentials.
        response
            What to decode the body into, as a return annotation would
            name it. A type checker reads a union as `Any`.
        path_params
            Values for placeholders `bind` has not filled. One that names
            no placeholder raises `RequestValidationError`.
        params
            Query parameters. A `None` value is omitted.

        Examples
        --------
        .. code-block:: python

            await self.request("GET", "/{id}", Item, {"id": 1})
        """
        runtime, call, errors = self._direct_call(
            method, path, response, path_params, params, headers, body,
            media_type, options,
        )
        reply = await run_async(runtime, call)
        return decode_result(runtime, reply, response, errors)
