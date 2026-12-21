# Congress.gov — Endpoint Reference Example

## Overview

The Congress.gov API is a real, read-oriented API used as a second reference implementation for Endpoint. Unlike the fictional Minecraft API, its routes and conventions are based on official service documentation.

This document explores namespace mounting, static and dynamic path bindings, reusable resources, API-key authentication, response envelopes, and offset-based pagination.

The Python examples are architectural sketches. They describe the intended developer experience, not an implemented Endpoint library or a complete Congress.gov SDK.

## API Configuration

| Property | Value |
| --- | --- |
| Host | `https://api.congress.gov` |
| Version | `v3` |
| Authentication | API key (for example, the `X-Api-Key` header) |
| Response format | JSON or XML; examples request JSON |
| Pagination | `limit`, `offset`, and page links in response metadata |
| Default page size | 20 |
| Maximum page size | 250 |

An API key is required. It should be supplied at runtime and kept out of source code, logs, and committed fixtures.

## Proposed Package Structure

```text
examples/congress/
├── example.md
├── client.py
├── models.py
├── exceptions.py
├── bills/
│   ├── namespace.py
│   ├── collection.py
│   └── resources/
│       ├── actions.py
│       ├── amendments.py
│       ├── committees.py
│       ├── cosponsors.py
│       ├── related_bills.py
│       ├── subjects.py
│       ├── summaries.py
│       ├── text.py
│       └── titles.py
├── members/
│   ├── namespace.py
│   └── resources/
│       ├── sponsored_legislation.py
│       └── cosponsored_legislation.py
└── congresses/
    └── namespace.py
```

This is a proposed layout. Only representative implementations are sketched in this document.

## Component Hierarchy

```text
Congress (Client)
├── Bills (Namespace)
│   ├── list()
│   ├── list_by_congress()
│   ├── list_by_type()
│   ├── retrieve()
│   ├── Actions (Resource)
│   ├── Amendments (Resource)
│   ├── Committees (Resource)
│   ├── Cosponsors (Resource)
│   ├── RelatedBills (Resource)
│   ├── Subjects (Resource)
│   ├── Summaries (Resource)
│   ├── Text (Resource)
│   └── Titles (Resource)
├── Members (Namespace)
│   ├── list()
│   ├── retrieve()
│   ├── list_by_state()
│   ├── list_by_district()
│   ├── list_by_congress()
│   ├── list_by_congress_and_district()
│   ├── SponsoredLegislation (Resource)
│   └── CosponsoredLegislation (Resource)
├── Congresses (Namespace)
│   ├── list()
│   ├── retrieve()
│   └── current()
├── CurrentBills (BillCollection mounted with a fixed Congress)
└── HouseBills (BillCollection mounted with a fixed Congress and bill type)
```

## API Contract

Paths below are relative to the relevant namespace. All listed operations use GET and require an API key.

### Bills Namespace

**Mount:** `/{version}/bill`

**Primary model:** `Bill`

| Operation | Method | Relative path | Response |
| --- | --- | --- | --- |
| `list()` | GET | `/` | BillPage |
| `list_by_congress(congress)` | GET | `/{congress}` | BillPage |
| `list_by_type(congress, bill_type)` | GET | `/{congress}/{bill_type}` | BillPage |
| `retrieve(congress, bill_type, bill_number)` | GET | `/{congress}/{bill_type}/{bill_number}` | BillResponse |

#### Bill Resources

Each resource is mounted beneath the selected bill and supplies a listing operation. Resource names describe Python components; URL segments follow the actual API.

| Resource | Mount path relative to Bills | Operation |
| --- | --- | --- |
| Actions | `/{congress}/{bill_type}/{bill_number}/actions` | `list()` |
| Amendments | `/{congress}/{bill_type}/{bill_number}/amendments` | `list()` |
| Committees | `/{congress}/{bill_type}/{bill_number}/committees` | `list()` |
| Cosponsors | `/{congress}/{bill_type}/{bill_number}/cosponsors` | `list()` |
| RelatedBills | `/{congress}/{bill_type}/{bill_number}/relatedbills` | `list()` |
| Subjects | `/{congress}/{bill_type}/{bill_number}/subjects` | `list()` |
| Summaries | `/{congress}/{bill_type}/{bill_number}/summaries` | `list()` |
| Text | `/{congress}/{bill_type}/{bill_number}/text` | `list()` |
| Titles | `/{congress}/{bill_type}/{bill_number}/titles` | `list()` |

### Members Namespace

**Mount:** `/{version}/member`

**Primary model:** `Member`

| Operation | Method | Relative path |
| --- | --- | --- |
| `list()` | GET | `/` |
| `retrieve(bioguide_id)` | GET | `/{bioguide_id}` |
| `list_by_state(state_code)` | GET | `/{state_code}` |
| `list_by_district(state_code, district)` | GET | `/{state_code}/{district}` |
| `list_by_congress(congress)` | GET | `/congress/{congress}` |
| `list_by_congress_and_district(congress, state_code, district)` | GET | `/congress/{congress}/{state_code}/{district}` |

| Resource | Mount path relative to Members | Operation |
| --- | --- | --- |
| SponsoredLegislation | `/{bioguide_id}/sponsored-legislation` | `list()` |
| CosponsoredLegislation | `/{bioguide_id}/cosponsored-legislation` | `list()` |

### Congresses Namespace

**Mount:** `/{version}/congress`

| Operation | Method | Relative path |
| --- | --- | --- |
| `list()` | GET | `/` |
| `retrieve(congress)` | GET | `/{congress}` |
| `current()` | GET | `/current` |

## Client Declaration

### `client.py`

```python
from endpoint import Client, namespace
from endpoint.auth import ApiKeyAuth

from .bills.namespace import Bills
from .bills.collection import BillCollection
from .members.namespace import Members
from .congresses.namespace import Congresses


class Congress(Client):
    host = "https://api.congress.gov"

    # Client-level API-key authentication and default query parameters.
    auth = ApiKeyAuth(name="X-Api-Key", location="header")
    query_params = {"format": "json"}

    @namespace(path="/{version}/bill", version="v3")
    def bills(self) -> Bills:
        ...

    @namespace(path="/{version}/member", version="v3")
    def members(self) -> Members:
        ...

    @namespace(path="/{version}/congress", version="v3")
    def congresses(self) -> Congresses:
        ...

    # Partial binding: the caller supplies bill_type.
    @namespace(
        path="/{version}/bill/{congress}/{bill_type}",
        version="v3",
        congress=119,
    )
    def current_bills(self) -> BillCollection:
        ...

    # Complete static binding of a reusable namespace.
    @namespace(
        path="/{version}/bill/{congress}/{bill_type}",
        version="v3",
        congress=119,
        bill_type="hr",
    )
    def house_bills(self) -> BillCollection:
        ...
```

The `current_bills` label is an example alias for the fixed 119th Congress; it does not roll forward automatically. The separate `congresses.current()` operation calls the API's current-Congress endpoint.

The client determines where each namespace is mounted. Static path parameters are supplied as keyword arguments and have no domain-specific meaning to Endpoint.

## Bills Namespace Implementation

### `bills/namespace.py`

```python
from endpoint import Namespace, resource, operation, OpMethod

from ..models import Bill, BillPage, BillResponse
from .resources.actions import Actions
from .resources.summaries import Summaries
from .resources.cosponsors import Cosponsors


class Bills(Namespace[Bill]):

    # Child resource mounts declare dynamic parent path parameters.
    @resource(path="/{congress}/{bill_type}/{bill_number}/actions")
    def actions(self) -> Actions:
        ...

    @resource(path="/{congress}/{bill_type}/{bill_number}/summaries")
    def summaries(self) -> Summaries:
        ...

    @resource(path="/{congress}/{bill_type}/{bill_number}/cosponsors")
    def cosponsors(self) -> Cosponsors:
        ...

    # Pagination and query parameters inferred from the signature.
    @operation(OpMethod.GET, "/")
    def list(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> BillPage:
        ...

    @operation(OpMethod.GET, "/{congress}")
    def list_by_congress(
        self,
        congress: int,
        limit: int = 20,
        offset: int = 0,
    ) -> BillPage:
        ...

    @operation(OpMethod.GET, "/{congress}/{bill_type}")
    def list_by_type(
        self,
        congress: int,
        bill_type: str,
        limit: int = 20,
        offset: int = 0,
    ) -> BillPage:
        ...

    # Return the API response envelope rather than the primary model.
    @operation(OpMethod.GET, "/{congress}/{bill_type}/{bill_number}")
    def retrieve(
        self,
        congress: int,
        bill_type: str,
        bill_number: int,
    ) -> BillResponse:
        ...
```

The remaining documented bill resources follow the same mounting pattern and are deliberately not implemented in this sketch.

## Reusable Bill Collection

### `bills/collection.py`

```python
from endpoint import Namespace, resource, operation, OpMethod

from ..models import Bill, BillPage, BillResponse
from .resources.actions import Actions
from .resources.summaries import Summaries


class BillCollection(Namespace[Bill]):

    @resource(path="/{bill_number}/actions")
    def actions(self) -> Actions:
        ...

    @resource(path="/{bill_number}/summaries")
    def summaries(self) -> Summaries:
        ...

    # Congress and bill type belong to the mount context.
    @operation(OpMethod.GET, "/")
    def list(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> BillPage:
        ...

    @operation(OpMethod.GET, "/{bill_number}")
    def retrieve(self, bill_number: int) -> BillResponse:
        ...
```

This namespace is reusable for any Congress and bill type. The class does not need to know which values were assigned by the client. Incomplete static bindings must be completed before invocation.

## Actions Resource

### `bills/resources/actions.py`

```python
from endpoint import Resource, operation, OpMethod

from ...models import BillAction, ActionPage


class Actions(Resource[BillAction]):

    # All parent identifiers are supplied by the bound component.
    @operation(OpMethod.GET, "/")
    def list(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> ActionPage:
        ...
```

`Actions` can be mounted under either `Bills` or `BillCollection`; the resource definition does not change.

## Members Namespace

### `members/namespace.py`

```python
from endpoint import Namespace, operation, OpMethod

from ..models import Member, MemberPage, MemberResponse


class Members(Namespace[Member]):

    @operation(OpMethod.GET, "/")
    def list(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> MemberPage:
        ...

    @operation(OpMethod.GET, "/{bioguide_id}")
    def retrieve(self, bioguide_id: str) -> MemberResponse:
        ...

    # Distinct operations may resolve similarly shaped API paths.
    @operation(OpMethod.GET, "/{state_code}")
    def list_by_state(
        self,
        state_code: str,
        limit: int = 20,
        offset: int = 0,
    ) -> MemberPage:
        ...

    @operation(OpMethod.GET, "/{state_code}/{district}")
    def list_by_district(
        self,
        state_code: str,
        district: int,
        limit: int = 20,
        offset: int = 0,
    ) -> MemberPage:
        ...

    @operation(OpMethod.GET, "/congress/{congress}")
    def list_by_congress(
        self,
        congress: int,
        limit: int = 20,
        offset: int = 0,
    ) -> MemberPage:
        ...
```

Unlike a server router, a client does not dispatch incoming requests by matching URLs. It resolves the explicitly invoked operation; similarly shaped path templates are therefore legitimate.

## Congresses Namespace

### `congresses/namespace.py`

```python
from endpoint import Namespace, operation, OpMethod

from ..models import CongressSession, CongressPage, CongressResponse


class Congresses(Namespace[CongressSession]):

    @operation(OpMethod.GET, "/")
    def list(self) -> CongressPage:
        ...

    @operation(OpMethod.GET, "/{congress}")
    def retrieve(self, congress: int) -> CongressResponse:
        ...

    @operation(OpMethod.GET, "/current")
    def current(self) -> CongressResponse:
        ...
```

## Data Models

### Response Envelopes

Congress.gov collection responses contain named data fields together with request metadata and pagination information. The data field varies by endpoint, for example `bills` or `actions`.

The domain model associated with a component is not necessarily its full wire response model. An operation's explicit return annotation should identify the response envelope.

### `models.py`

```python
from typing import Generic, TypeVar

from pydantic import BaseModel, Field


T = TypeVar("T")


class Pagination(BaseModel):
    count: int
    next: str | None = None
    previous: str | None = None


class Response(BaseModel):
    request: dict


class Page(Response, Generic[T]):
    pagination: Pagination


class Bill(BaseModel):
    congress: int
    bill_type: str = Field(alias="type")
    number: str
    title: str


class BillPage(Page[Bill]):
    bills: list[Bill]


class BillResponse(Response):
    bill: Bill


class BillAction(BaseModel):
    action_date: str = Field(alias="actionDate")
    text: str
    action_code: str | None = Field(
        default=None,
        alias="actionCode",
    )


class ActionPage(Page[BillAction]):
    actions: list[BillAction]
```

These are illustrative model subsets, not exhaustive validated schemas. The member, Congress, summary and cosponsor models are referenced but not defined here. The generic `Page[T]` carries pagination metadata; concrete subclasses define their actual collection wire keys. The model adapter must preserve aliases. Equivalent models could use msgspec, dataclasses or TypedDict where supported.

## Usage

```python
import os

congress = Congress(
    api_key=os.environ["CONGRESS_API_KEY"],
)

# Standard namespace operations.
congress.bills.list(limit=50)
congress.bills.list_by_congress(119)
congress.bills.list_by_type(119, "hr")

# Statically bound namespace.
congress.house_bills.list()
congress.house_bills.retrieve(1)

# Complete a partially bound namespace.
senate_bills = congress.current_bills.bind(bill_type="s")
senate_bills.list()

# Bind bill identity once for child operations.
bill = congress.bills.bind(
    congress=119,
    bill_type="hr",
    bill_number=1,
)

bill.actions.list()
bill.summaries.list()
bill.cosponsors.list()

# Other namespaces.
congress.members.list_by_state("LA")
congress.congresses.current()
```

Binding should create an independent context, make no network requests, and preserve the parent client runtime. Descendants inherit matching path bindings; unrelated bindings must not become request query parameters.

### Resolved Paths

| Invocation | Path |
| --- | --- |
| `bills.list()` | `/v3/bill` |
| `bills.list_by_congress(119)` | `/v3/bill/119` |
| `bills.list_by_type(119, "hr")` | `/v3/bill/119/hr` |
| `house_bills.list()` | `/v3/bill/119/hr` |
| `house_bills.retrieve(1)` | `/v3/bill/119/hr/1` |
| `current_bills.bind(bill_type="s").list()` | `/v3/bill/119/s` |
| Bound `bill.actions.list()` | `/v3/bill/119/hr/1/actions` |
| `members.list_by_state("LA")` | `/v3/member/LA` |
| `congresses.current()` | `/v3/congress/current` |

Each path resolves relative to the client host. Default `format=json`, pagination parameters and runtime authentication are applied independently of path resolution.

## Development Concepts

| Concept | Example |
| --- | --- |
| Client-level authentication | API key through an authentication strategy |
| Client-level query defaults | `format=json` |
| Namespace mount configuration | `@namespace(path=..., version="v3")` |
| Static parameter binding | `version="v3"`, `congress=119` |
| Partial binding | `current_bills` |
| Reusable namespace | `BillCollection` |
| Reusable resource | `Actions` |
| Parameterized resource mounts | Bill-specific actions and summaries |
| Explicit operation selection | Distinct member and state lookup methods |
| Response model attachment | `Namespace[Bill]` versus `BillResponse` |
| Named collection envelopes | `BillPage.bills`, `ActionPage.actions` |
| Alias-aware models | `bill_type` maps to `type` |
| Offset pagination | `limit`, `offset`, next-link metadata |
| Binding isolation | Independent client and component instances |
| Error handling | Endpoint-native errors with optional API-specific mappings |

### Implementation Considerations

- Decorated namespace and resource methods are declarations; their bound attributes expose instances, not ordinary callable methods. Static typing must reflect this descriptor behavior.
- Unresolved path placeholders must be reported before network execution.
- Static bindings must not be silently replaced by incompatible dynamic bindings.
- Mount templates and operation templates should compose through a common path abstraction; values should be encoded safely.
- Model resolution must honor explicit return annotations even when a namespace has a primary model.
- Pagination should retain query defaults and authentication without forwarding credentials to untrusted origins from response links.
- API errors are not given custom schemas here because their formats have not been specified in this example.

## Comparison with Minecraft

| Capability | Minecraft (fictional) | Congress.gov (real) |
| --- | --- | --- |
| Authentication | Bearer token | API key |
| Versioning | Namespace version | API-wide v3 |
| Static mount values | Region and version | Version, Congress, bill type |
| Dynamic identifiers | Server ID, world ID | Congress, bill type, bill number |
| Pagination | Cursor-based | Offset and next links |
| Response payloads | Domain models and generic envelopes | Named endpoint-specific envelopes |
| Operations | Reads, writes, actions, files | Documented GET operations |
| Binding reuse | Regional server namespaces | Reusable bill collections |

## Scope

This is a reference document for exploring Endpoint's proposed public API and architectural responsibilities. It is not runnable as written without an implementation of Endpoint and the remaining model/resource classes. No live API requests, credentials, SDK implementation, or Endpoint infrastructure are included.

## Sources

- [Congress.gov API reference](https://api.congress.gov/)
- [Library of Congress API repository and conventions](https://github.com/LibraryOfCongress/api.congress.gov)
- [Bill endpoint documentation](https://github.com/LibraryOfCongress/api.congress.gov/blob/main/Documentation/BillEndpoint.md)
- [api.data.gov developer manual](https://api.data.gov/docs/developer-manual/)
