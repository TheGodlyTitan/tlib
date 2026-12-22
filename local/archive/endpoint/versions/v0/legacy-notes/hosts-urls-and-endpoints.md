# Hosts, URLs, and Endpoints

## Overview

URL handling is more than concatenating a base URL and a path. APIs differ in host structure, path conventions, query serialization, encoding, redirects, and routing.

Endpoint should accommodate these differences without assuming every API follows the same conventions.

## Host management

Potential host structures include:

| Type | Example |
|---|---|
| Standard | `https://api.example.com` |
| Versioned host | `https://v2.api.example.com` |
| Versioned path | `https://api.example.com/v2` |
| Regional | `https://us.api.example.com` |
| Environment-specific | `https://sandbox.example.com` |
| Multi-service | `https://users.example.com` |
| Tenant-specific | `https://{tenant}.example.com` |
| Dynamic | Host supplied by an API response |

Potential host capabilities:

- Base URL configuration.
- Multiple hosts.
- Environment-specific and regional hosts.
- Host overrides at namespace or endpoint level.
- Tenant-specific host resolution.
- Dynamic host resolution.
- Host validation.

A client should not assume every API uses exactly one host.

## Endpoint definitions

An endpoint describes an individual API operation independently of execution.

Potential properties:

- HTTP method.
- URL path.
- Path parameters.
- Query parameters.
- Headers.
- Request body configuration.
- Authentication requirements.
- Response configuration.

Conceptual example:

```python
Endpoint(
    method="GET",
    path="/users/{user_id}",
)
```

Prefer declarative definitions where practical. Do not require every endpoint to be a custom class, but preserve the ability to customize endpoint behavior.

## Path conventions

APIs may use standard resources, nested resources, action paths, versioned paths, locale prefixes, file paths, and catch-all paths.

Examples:

```text
/users
/users/123
/users/123/orders
/users/123/activate
/v2/users
/en/users
/files/{file_id}/download
```

Paths may differ in trailing slash usage, capitalization, case sensitivity, and extensions.

**Direction:** Preserve explicitly defined paths. Do not silently normalize potentially meaningful API-specific conventions.

## Path parameters

Path substitution must account for reserved URL characters and encoding.

For example, an identifier containing `/` may need to be encoded as one path segment rather than interpreted as multiple segments.

Consider:

- Spaces and Unicode.
- Reserved characters (`?`, `#`, `/`, `%`).
- Already encoded values.
- Optional and required parameters.
- Missing parameters.
- Identifiers containing slashes.

**Direction:** Encode parameter values appropriately per path segment. Avoid naive string replacement.

## Query parameters

APIs may encode collections and complex values in different ways:

| Convention | Example |
|---|---|
| Repeated keys | `?id=1&id=2` |
| Comma-separated | `?id=1,2` |
| Bracket notation | `?id[]=1&id[]=2` |
| Indexed notation | `?id[0]=1&id[1]=2` |
| Space-separated | `?id=1%202` |
| JSON encoded | `?filter=...` |

Other differences include null values, empty strings, booleans, nested dictionaries, duplicate keys, and parameter ordering.

**Direction:** Delegate standard query encoding to HTTPX. Provide customization for nonstandard API conventions rather than building a universal serializer.

## URL composition

Request construction must handle:

- Base URLs with existing query parameters.
- Paths with existing query strings.
- Endpoint-level and request-level parameters.
- Duplicate query parameter names.
- Relative paths.
- Absolute URLs.
- Fragments.

Define predictable precedence and merging rules for client-, namespace-, endpoint-, and request-level configuration.

## Redirects and dynamic URLs

APIs may redirect to CDNs, file storage, regional services, or authentication providers.

Consider redirect following, maximum redirect count, method changes, body preservation, cookies, and credential forwarding.

**Security requirement:** Do not automatically forward credentials to arbitrary redirect destinations.

Redirect behavior should be configurable through the transport layer and use HTTPX capabilities where appropriate.

## URL size and HTTP methods

Some APIs impose URL length limits. Large filters or identifier lists may need a POST request body instead of query parameters.

Do not assume HTTP methods always map to conventional CRUD behavior. Support standard methods and allow custom methods where appropriate.

## Network and host configuration

Potential scenarios include nonstandard ports, local development, IPv4/IPv6, internationalized domain names, proxies, custom CA certificates, TLS configuration, private network addresses, and potentially Unix domain sockets.

Do not unnecessarily require every host to be a publicly accessible HTTPS domain.

## Signed and presigned URLs

Signed URLs may be invalidated if their URL, query parameters, or signed headers are modified after signing.

Avoid unintended query reordering, re-encoding, added defaults, host changes, or reconstruction of already signed URLs.

**Direction:** Allow complete URLs to reach request execution without unintended modification of signature-sensitive components.

## Responsibility boundaries

| Component | Responsibility |
|---|---|
| Host management | Base URLs, host selection, environment resolution |
| Endpoint definitions | Paths, methods, path parameter definitions |
| Request builder | URL composition, parameter merging, encoding |
| Authentication | URL-based authentication and signing extensions |
| Transport | Redirects, proxies, TLS, network configuration |
| Response handling | Redirect responses and returned resource URLs |

## Open design questions

- How are multiple hosts registered and selected?
- What is the precedence between client, namespace, endpoint, and request host configuration?
- How are absolute URLs handled?
- How are signed URLs protected from unintended modification?
- What are the exact path normalization and parameter encoding rules?
- How are duplicate query parameters merged or preserved?
