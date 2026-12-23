# Endpoint - Ideas

## Adapter Protocol

The adapters share a contract but almost no code: each has its own decoding, conversion and exceptions, and 
only the empty-body and bytes checks repeat. A protocol also lets people write an adapter without importing 
or inheriting from Endpoint.

```python
class Adapter(Protocol):
    """Turns response bodies into typed values, and values into JSON."""

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` built into `target`.

        An empty body returns `None`. A `target` of `None` returns
        plain parsed values.

        Raises
        ------
        `ResponseDecodingError`
            If `content` is not valid JSON.
        `ResponseValidationError`
            If the values do not satisfy `target`.
        """
        ...

    def convert(self, value: Any, target: Any) -> Any:
        """Return already parsed values built into `target`.

        Raises
        ------
        `ResponseValidationError`
            If `value` does not satisfy `target`.
        """
        ...

    def encode(self, value: Any) -> bytes:
        """Return `value` as JSON, passing `bytes` through unchanged.

        Raises
        ------
        `RequestEncodingError`
            If `value` cannot be written as JSON.
        """
        ...
```