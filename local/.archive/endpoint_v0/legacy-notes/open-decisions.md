# Open Architectural Decisions

This document tracks questions that remain unresolved. Suggestions elsewhere in the documentation should not be treated as finalized decisions unless they are explicitly marked as such.

## Client and lifecycle

- [ ] Should the public client be concrete, abstract, or extensible through composition?
- [ ] What exactly does the client own?
- [ ] How are externally managed HTTPX clients injected?
- [ ] How are sync and async configurations kept consistent?
- [ ] What is the expected behavior when a client is closed?
- [ ] How are shared components created and disposed of?

## Hosts and URLs

- [ ] How are multiple hosts registered and selected?
- [ ] What is the precedence between client, namespace, endpoint, and request host configuration?
- [ ] How are absolute URLs handled?
- [ ] How are signed URLs protected from unintended modification?
- [ ] What are the exact path normalization and parameter encoding rules?
- [ ] How are duplicate query parameters merged or preserved?

## Namespaces and endpoints

- [ ] Do namespaces own endpoint definitions or expose resources that use them?
- [ ] How are nested namespaces represented?
- [ ] Are endpoint definitions declarative, class-based, or a combination?
- [ ] How can SDK developers customize endpoint execution?

## Requests and responses

- [ ] What is the public request abstraction?
- [ ] What is the public response abstraction?
- [ ] Does the response wrapper expose the underlying HTTPX response?
- [ ] How are raw, JSON, text, binary, and streaming responses represented?
- [ ] Where are request and response serialization hooks applied?
- [ ] How are API-specific response envelopes handled by SDKs?

## Authentication and errors

- [ ] What is the authentication interface?
- [ ] How are token refresh and request signing supported?
- [ ] How are generic Endpoint exceptions extended by SDKs?
- [ ] How are API error response bodies exposed without imposing a schema?
- [ ] How should credentials behave across redirects and multiple hosts?

## Extensibility

- [ ] What is the middleware execution model?
- [ ] Which lifecycle hooks are actually necessary?
- [ ] How are custom transports registered?
- [ ] How are retries configured without unsafe duplicate operations?
- [ ] Which optional capabilities belong in Endpoint versus separate packages?

## Project identity and packaging

- [ ] Keep Endpoint or rename to ClientCore/APICore?
- [ ] What license should the project use?
- [ ] What Python versions will be supported?
- [ ] What is the intended public package and import structure?
- [ ] What dependencies are required versus optional?

## Scope

- [x] Focus on outbound HTTP API client infrastructure.
- [x] Support sync and async execution.
- [x] Remain data-modeling agnostic.
- [x] Keep webhook hosting outside the core project.
- [x] Keep WebSocket functionality outside the core project.

The checked items represent the current design direction from project discussions. They do not imply that implementation details are complete.
