# Responses and Errors

## Response handling

Response handling provides consistent access to HTTP responses and response data.

Potential responsibilities:

- Status code inspection.
- Header access.
- Raw response access.
- JSON decoding.
- Text decoding.
- Binary response handling.
- Response metadata.
- Optional deserialization hooks.

## Model-agnostic response processing

Endpoint must not require responses to become Pydantic, msgspec, or other framework-specific models.

A useful default is to expose raw or decoded response data and let the SDK resource layer perform API-specific extraction and model construction.

Example:

```python
response = await client.get("/cards/base1-4")
data = response.json()

# The SDK decides how to construct its model.
card = PokemonCard.model_validate(data)
```

The model construction above is SDK behavior, not Endpoint behavior.

An API may return an envelope such as `{"data": ...}`. Extracting that API-specific field belongs in the SDK unless a generic, explicitly configured response-processing hook is used.

## Response formats

The framework should account for:

- JSON.
- Text.
- Binary content.
- Raw HTTP responses.
- Streaming responses.
- Empty responses such as those associated with some 204 operations.

The public response abstraction and its relationship to the underlying HTTPX response remain open design decisions.

## Error handling

Endpoint should provide generic request, transport, authentication, and response exceptions. SDK developers should be able to extend the exception infrastructure for API-specific errors.

Potential conceptual hierarchy:

```text
EndpointError
├── RequestError
│   ├── ConnectionError
│   ├── TimeoutError
│   └── RequestConfigurationError
├── ResponseError
│   ├── HTTPStatusError
│   └── ResponseDecodeError
└── AuthenticationError
```

The exact names and hierarchy are not finalized.

## Error boundaries

Endpoint can identify generic HTTP and transport failures. It should not assume every API uses the same error response schema or error-code conventions.

SDK-specific error parsing can build on the generic response and exception infrastructure.

## Open design questions

- What is the public response abstraction?
- Does it expose the underlying HTTPX response?
- How are raw, JSON, text, binary, and streaming responses represented?
- Where are deserialization hooks applied?
- How are API error response bodies exposed without imposing a schema?
- How should SDK-specific exceptions extend Endpoint exceptions?
