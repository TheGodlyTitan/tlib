from __future__ import annotations
from typing import TYPE_CHECKING, cast

from endpoint.binding import check_called
from endpoint.messages import HTTPMethod
from endpoint.pagination import PAGE_CEILING

from .declared import Operation

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any, Unpack
    from endpoint.errors import ErrorRule
    from .declarator import Declarator
    from .format import Format
    from .options import OperationOptions
    from .pages import NextPage


__all__ = (
    "operation",
)


class OperationDecorator:
    """Declares API calls, by any method or by one of the common five.

    ``operation.get("/")`` is ``operation(HTTPMethod.GET, "/")``. Any other
    method is named in the general form.
    """

    def __call__(
        self,
        method:     str | HTTPMethod,
        path:       str                                     = "/",
        response:   Any                                     = None,
        unwrap:     Callable[[Any], Any] | None             = None,
        status:     int | None                              = None,
        errors:     Mapping[int, ErrorRule]                 = {},
        auth:       bool | None                             = None,
        media_type: str | None                              = None,
        retry:      bool | None                             = None,
        headers:    Mapping[str, str]                       = {},
        next_page:  NextPage | None                         = None,
        page_limit: int                                     = PAGE_CEILING,
        formats:    tuple[Format[Any], ...]                 = (),
    ) -> Declarator:
        """Declare one API call on a component.

        The decorated function's body is never executed. Its signature says
        what the caller passes, its return annotation says what comes back,
        and both are read once when the operation is first used. The
        component decides whether the call blocks or is awaited, where the
        declaration may be written ``def`` or ``async def``.

        Parameters
        ----------
        method
            An `HTTPMethod`, or any other method as a string.
        path
            The operation's path relative to its component's. Defaults to
            the component's own path.
        response
            The response model, where it differs from the return
            annotation. `None` reads the annotation, then the component's
            `MODEL`.
        unwrap
            Picks the result out of what `response` names, for an API that
            wraps it: ``response=Record[Card], unwrap=attrgetter("data")``.
            The return annotation is then what this returns. `next_page`
            still receives the whole envelope. It is not called for an empty
            body, and failing raises `ResponseValidationError`.
        status
            The single status treated as success. `None` accepts any 2xx,
            which is what a read operation usually wants.
        errors
            Status-to-exception overrides for this operation alone. These
            win over the component's own map.
        auth
            Whether to send credentials. `None` inherits the component's
            `AUTH`, and a component declaring none sends them.
        media_type
            The response media type to ask for, sent as ``Accept``, and to
            require. A body or stream labelled as another type raises
            `ResponseDecodingError`; an unlabelled one passes.
        headers
            Headers this operation always sends. An argument or a call's
            `RequestOptions` replaces one of the same name. An ``Accept``
            here replaces the one `media_type` sends, and requires nothing.
        next_page
            What follows a page, given the page and the arguments that
            fetched it by name. A mapping repeats the call with those
            arguments changed, a string is the next page's URL, and `None`
            or an empty string ends the walk. Declaring it lets a caller
            read every page with ``.pages(...)``, or what they hold with
            ``.items(...)``.
        page_limit
            Pages a walk may yield before it raises `PaginationError`.
        formats
            Other representations the same arguments can ask for, each with a
            model of its own. A caller picks one with ``.using(...)``.
        retry
            Whether the client's retry policy may repeat this call. `None`
            allows it for an idempotent method, or any method carrying an
            idempotency key.

        Examples
        --------
        .. code-block:: python

            class Servers(Resource[Server]):
                PATH = "/servers"

                @operation.get("/{server_id}")
                def retrieve(self, server_id: str) -> Server: ...
        """
        check_called("operation", method)
        check_called(f"operation.{str(method).lower()}", path)

        def decorate(fn: Callable[..., Any]) -> Operation[Any, ..., Any]:
            return Operation(
                method     = method,
                path       = path,
                fn         = fn,
                response   = response,
                unwrap     = unwrap,
                status     = status,
                errors     = errors,
                auth       = auth,
                media_type = media_type,
                headers    = headers,
                retry      = retry,
                next_page  = next_page,
                page_limit = page_limit,
                formats    = formats,
            )
        return cast("Declarator", decorate)

    def get(
        self, path: str = "/", **options: Unpack[OperationOptions],
    ) -> Declarator:
        """Declare a ``GET`` call, with the options `operation` takes."""
        return self(HTTPMethod.GET, path, **options)

    def post(
        self, path: str = "/", **options: Unpack[OperationOptions],
    ) -> Declarator:
        """Declare a ``POST`` call, with the options `operation` takes."""
        return self(HTTPMethod.POST, path, **options)

    def put(
        self, path: str = "/", **options: Unpack[OperationOptions],
    ) -> Declarator:
        """Declare a ``PUT`` call, with the options `operation` takes."""
        return self(HTTPMethod.PUT, path, **options)

    def patch(
        self, path: str = "/", **options: Unpack[OperationOptions],
    ) -> Declarator:
        """Declare a ``PATCH`` call, with the options `operation` takes."""
        return self(HTTPMethod.PATCH, path, **options)

    def delete(
        self, path: str = "/", **options: Unpack[OperationOptions],
    ) -> Declarator:
        """Declare a ``DELETE`` call, with the options `operation` takes."""
        return self(HTTPMethod.DELETE, path, **options)


operation = OperationDecorator()
"""The decorator that declares one API call on a component."""
