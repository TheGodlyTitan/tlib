from __future__ import annotations
from typing import TYPE_CHECKING, overload

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    from endpoint.adapters import ResponseAdapter
    from .signature import Signature


__all__ = (
    "Webhook",
)


class Webhook:
    """Turns a delivery into a model once its signature is proved.

    It holds no connection and works the same in blocking and async code.

    Examples
    --------
    .. code-block:: python

        hook = Webhook(
            TimestampedSignature("stripe-signature", secret),
            PydanticAdapter(),
        )

        @app.post("/hooks")
        async def receive(request: Request) -> None:
            event = hook.parse(await request.body(), request.headers, Event)
    """

    def __init__(self, signature: Signature, adapter: ResponseAdapter) -> None:
        self.signature = signature
        self.adapter   = adapter

    @overload
    def parse[T](
        self, body: bytes, headers: Mapping[str, str], event: type[T],
    ) -> T: ...
    @overload
    def parse(
        self, body: bytes, headers: Mapping[str, str], event: Any,
    ) -> Any: ...
    def parse(
        self, body: bytes, headers: Mapping[str, str], event: Any,
    ) -> Any:
        """Return a genuine delivery decoded into `event`.

        Parameters
        ----------
        body
            The body as it arrived. One parsed and written out again no
            longer matches its signature.
        event
            The model to decode into. A type checker reads a union as
            `Any`.

        Raises
        ------
        `SignatureError`
            If the delivery is not genuine. Its body is not decoded.
        `ResponseDecodingError`
            If the body is not JSON.
        `ResponseValidationError`
            If the body does not satisfy `event`.
        """
        self.signature.verify(body, headers)
        return self.adapter.decode(body, event)
