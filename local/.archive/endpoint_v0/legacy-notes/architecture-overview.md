# Architecture Overview

## Architectural intent

Endpoint is a modular foundation for building API clients, not simply an HTTP wrapper.

Its architecture should separate client lifecycle, API organization, request preparation, authentication, transport execution, and response processing.

## Major layers

### Client layer

The public entry point into Endpoint. It coordinates configuration, shared components, execution, and lifecycle.

### Organization layer

Represents the API structure through hosts, namespaces, and endpoint definitions.

### Communication layer

Prepares requests and executes them through a transport. Authentication is applied as part of request preparation or execution according to the final design.

### Processing layer

Makes responses accessible, handles decoding, and provides generic error behavior.

### Extension layer

Allows SDK developers to customize request/response processing, transports, authentication, and other behavior.

```text
API SDK
  └── Endpoint
        ├── Client
        │     ├── Sync client
        │     └── Async client
        ├── Organization
        │     ├── Hosts
        │     ├── Namespaces
        │     └── Endpoint definitions
        ├── Communication
        │     ├── Request construction
        │     ├── Authentication
        │     └── Transport
        ├── Processing
        │     ├── Response handling
        │     └── Error handling
        └── Extensions
              ├── Middleware and hooks
              ├── Custom transports
              └── Custom serializers
```

## Conceptual request pipeline

```text
Host Resolution
      ↓
Endpoint Resolution
      ↓
Request Construction
      ↓
Authentication and Preparation
      ↓
Transport Execution
      ↓
Response Handling
```

The exact ordering and responsibilities of individual stages remain subject to design.

## Separation of concerns

- A **Host** identifies the server or base address.
- A **URL** represents a resolved destination.
- An **Endpoint** describes an API operation, including its method and path.
- A **Request** represents a particular invocation of an operation.
- A **Transport** performs the network communication.
- A **Response** exposes the result of that communication.

These concepts are related but should not be treated as interchangeable.

## Avoid premature package design

The architecture describes responsibilities, not a mandatory folder tree. Packages and classes should be introduced when their boundaries are clear and useful. Some responsibilities may be combined if doing so produces a simpler design.
