# Project Overview

## Purpose

Endpoint is a lightweight, extensible foundation for building API clients in Python.

It is intended to serve as reusable infrastructure for independently developed SDKs. Rather than repeatedly implementing HTTP communication, host configuration, endpoint definitions, namespaces, authentication, request construction, response processing, and error handling, SDK developers can build on a shared foundation.

Endpoint is API-agnostic. It should not contain API-provider-specific models, endpoints, or business logic.

## Primary goals

- Provide a consistent foundation for building API clients.
- Support synchronous and asynchronous HTTP communication.
- Remain independent of specific API providers.
- Remain independent of data-modeling and validation libraries.
- Allow SDK developers to customize behavior without modifying Endpoint.
- Keep the framework lightweight and avoid abstractions without practical value.

## Intended relationship to SDKs

An individual SDK owns its domain models, API resources, domain services, API-specific serialization/deserialization, and API-specific behavior.

Endpoint supplies the reusable client infrastructure underneath those SDK components.

```text
Individual API SDK
  ├── Domain Models
  ├── API Resources
  ├── Domain Services
  ├── API-specific serialization/deserialization
  ├── API-specific exceptions and behavior
  └── Endpoint dependency
        ├── Client infrastructure
        ├── Host management
        ├── Namespaces
        ├── Endpoint definitions
        ├── Request construction and execution
        ├── Authentication
        ├── Response handling
        ├── Error infrastructure
        └── Transport
```

## What Endpoint provides

- Client configuration and lifecycle management.
- Host and URL resolution.
- Namespace organization.
- Declarative endpoint definitions.
- Request construction and execution.
- Extensible authentication.
- Response access and processing.
- Generic error infrastructure.
- Interchangeable transport implementations.

## Project identity

The working name is **Endpoint**. The name is reasonable and recognizable in API development, but it can imply a narrower focus on individual API endpoints rather than the broader client infrastructure.

## Project status

- Proposed development.
- MIT License, open source & contributions.
- Public interfaces and package organization are not finalized.
