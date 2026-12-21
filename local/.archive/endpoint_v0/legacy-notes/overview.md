# Endpoint

## Goal

I want to seperate my src/scrydex/ into three bounded areas, and projects.
- Endpoint -> API Infrastrcuture, project agnostic
- Scrydex -> Scrydex API Wrapper & SDK
- Integrity -> Scrydex API Data Integrity Checker

## Overview

Endpoint is a Python library that provides reusable infrastructure for building API clients.

The idea is to take established API design patterns and consolidate them into an importable, standardized framework, allowing developers to focus on defining an API's behavior rather than repeatedly implementing its underlying infrastructure.

## How it fits with scrydex.py

The intention is to split the API framework from the scrydex.py.
But allow the framework to work with other APIs as well.

## Examples

`sketch/endpoint/`  - Core Package Concept
`sketch/github/`    - Usage Concept (api.github.com)
`sketch/congress/`  - Usage Concept (api.congress.gov)
`sketch/scrydex/`   - Usage Concept (api.scrydex.com)

## Composition

```python
Client
├── Resource
│   ├── Operation
│   └── Resource
│       └── Operation
├── Namespace
│   ├── Resource
│   │   └── Operation
│   └── Namespace
│       └── Resource
└── Operation (optional direct client operation)
```

## Building Techniques

We should build "Fake" API structures and build around those
as well as existing API Structures to do full testing
Those real APIS should be free. The Fake APIs can be used
to represent other API structures that no free APIS exist
for.

## Canidates
- api.minecraft.com (Fake)
- api.congress.com (Real)
- api.scrydex.com (Real - Full intergration)

## Errors

EndpointError
├── DefinitionError
├── ConfigurationError
├── RequestError
│   ├── RequestValidationError
│   └── RequestEncodingError
├── TransportError
│   └── TransportTimeoutError
├── DeadlineExceededError
├── HTTPStatusError
│   ├── BadRequestError          # 400
│   ├── AuthenticationError      # 401
│   ├── ForbiddenError           # 403
│   ├── NotFoundError            # 404
│   ├── ConflictError            # 409
│   ├── UnprocessableEntityError # 422
│   ├── RateLimitError           # 429
│   └── InternalServerError      # 500
├── ResponseError
│   ├── ResponseDecodingError
│   └── ResponseValidationError
└── PaginationError