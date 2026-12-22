# Authentication

## Purpose

Authentication provides extensible mechanisms for applying credentials to requests.

It should not be hardcoded into the client or tied to one API provider.

## Potential built-in approaches

- API key.
- Bearer token.
- Basic authentication.
- Custom authentication.

## Potential future capabilities

- OAuth 2.0.
- Token refresh.
- Authentication state management.
- Request signing.
- URL-based authentication where required.

## Responsibilities and boundaries

Authentication concerns the mechanics of applying credentials to a request.

Authorization—deciding what an authenticated user is permitted to access—is generally API- or application-specific and should not become Endpoint business logic.

Authentication may interact with request preparation, middleware, transport behavior, and signed URL handling. The precise lifecycle and interface remain to be designed.

## Security considerations

- Avoid leaking credentials in logs.
- Do not automatically forward credentials to arbitrary redirect destinations.
- Handle token refresh without unsafe concurrent refresh behavior.
- Avoid modifying signed requests after their signature has been calculated.
- Make credential ownership and cleanup clear.

## Open design questions

- What is the authentication interface?
- How are custom authentication implementations registered?
- How are token refresh and request signing supported?
- Is authentication applied before or within the middleware pipeline?
- How should credentials behave across redirects and multiple hosts?
