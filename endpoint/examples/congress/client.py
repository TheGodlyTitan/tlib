"""Holds the Congress.gov API wrapper, declared against Endpoint.

A working wrapper for a real, read-only API. Every route here is one the
service documents; every response key is one it actually sends.

What this API exercises that the fictional one does not:

| Trait | Where it shows |
|---|---|
| Auth failure answered 403, not 401 | `ERRORS` on the client |
| A pagination link given as a full URL | ``pagination.py`` |
| A rate-limit budget reported in headers | `ratelimit.py` |
| A response key that disagrees with its path | `TextResponse` |
| A collection nested two levels deep | `SubjectsPage` |
| A sort value containing a space | `Sort` |
| One component reused at two mounts | `Bills` under bill and law |

Nothing here sends a request without a key, and the tests drive it through
a mock transport.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Annotated, Any
from operator import attrgetter

from endpoint import (
    AuthenticationError,
    PydanticAdapter,
    AsyncNamespace,
    AsyncResource,
    AsyncClient,
    ApiKeyAuth,
    namespace,
    operation,
    resource,
    Query,
    Path,
)

from .errors import CongressError
from .pagination import next_link
from .sorting import Sort
from .models import (
    CosponsorsResponse,
    SponsoredItemPage,
    AmendmentResponse,
    SummariesResponse,
    RelatedBillPage,
    CongressResponse,
    AmendmentPage,
    TitlesResponse,
    MemberResponse,
    CommitteePage,
    AmendmentType,
    SubjectsPage,
    TextResponse,
    BillResponse,
    CongressPage,
    ActionsPage,
    MemberPage,
    BillPage,
    Amendment,
    BillType,
    Congress,
    LawType,
    Member,
    Bill,
)

if TYPE_CHECKING:
    from typing import Unpack

    from endpoint import ClientOptions


__all__ = (
    "MAX_PAGE_SIZE",
    "AsyncCongress",
    "HouseBills",
    "Amendments",
    "Congresses",
    "HOST",
    "Members",
    "Bills",
)


HOST = "https://api.congress.gov"
"""The live host. Every path below is relative to it."""

MAX_PAGE_SIZE = 250
"""The largest ``limit`` the API accepts. Its default is 20."""


# ── Shared Listing ───────────────────────────────────────────────────────────

class Listing[PageT](AsyncResource[PageT]):
    """A sub-resource that is one listing, answering in its own page.

    Each mount names its path and page. The path of a bill's comes beneath
    the bill's own, so none restates the congress, type and number.
    """

    @operation.get("/", next_page=next_link)
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> PageT: ...


# ── Bills ────────────────────────────────────────────────────────────────────

class BillItem(AsyncResource[Bill]):
    """One identified bill and everything hanging beneath it.

    Reached through `Bills.item`, which supplies the identity triple. The
    nine sub-resources mount here rather than on `Bills` so that they
    are only reachable once a bill is actually identified.
    """

    PATH = "/{congress}/{bill_type}/{bill_number}"

    @resource(path="/actions")
    def actions(self) -> Listing[ActionsPage]: ...

    @resource(path="/cosponsors")
    def cosponsors(self) -> Listing[CosponsorsResponse]: ...

    @resource(path="/summaries")
    def summaries(self) -> Listing[SummariesResponse]: ...

    @resource(path="/titles")
    def titles(self) -> Listing[TitlesResponse]: ...

    @resource(path="/text")
    def text(self) -> Listing[TextResponse]:
        """The published versions, answered under a ``textVersions`` key."""
        ...

    @resource(path="/subjects")
    def subjects(self) -> Listing[SubjectsPage]: ...

    @resource(path="/relatedbills")
    def related(self) -> Listing[RelatedBillPage]: ...

    @resource(path="/committees")
    def committees(self) -> Listing[CommitteePage]: ...

    @resource(path="/amendments")
    def amendments(self) -> Listing[AmendmentPage]: ...

    @operation.get(
        "/",
        response = BillResponse,
        unwrap   = attrgetter("bill"),
    )
    def retrieve(
        self,
        congress:    Annotated[int, Path()],
        bill_type:   Annotated[BillType, Path()],
        bill_number: Annotated[int, Path()],
    ) -> Bill: ...


class Bills(AsyncNamespace[BillPage]):
    """Bills and resolutions, filtered by Congress and type.

    The API narrows this collection by path rather than by query: the
    same listing operation serves ``/bill``, ``/bill/{congress}`` and
    ``/bill/{congress}/{billType}`` at three different depths, so each
    is a separate operation rather than one with optional parameters.
    """

    @resource()
    def item(self) -> BillItem: ...

    @operation.get("/", next_page=next_link)
    def list(
        self,
        offset:         Annotated[int, Query()]        = 0,
        limit:          Annotated[int, Query()]        = 20,
        sort:           Annotated[Sort | None, Query()] = None,
        from_date_time: Annotated[str | None, Query(alias="fromDateTime")] = None,
        to_date_time:   Annotated[str | None, Query(alias="toDateTime")]   = None,
    ) -> BillPage:
        """List bills across every Congress, most recently updated first.

        Parameters
        ----------
        limit
            Items per page, at most `MAX_PAGE_SIZE`. The API ignores a
            larger value rather than rejecting it.
        sort
            Such as `Sort.newest`, sent as ``updateDate desc``. The API
            orders bills sharing a date differently on each page, so a
            walk may repeat some and miss others.
        from_date_time, to_date_time
            An ISO 8601 instant with a ``Z`` suffix, such as
            ``2026-01-01T00:00:00Z``. `None` leaves the bound open.
        """
        ...

    @operation.get("/{congress}", next_page=next_link)
    def by_congress(
        self,
        congress: Annotated[int, Path()],
        offset:   Annotated[int, Query()]        = 0,
        limit:    Annotated[int, Query()]        = 20,
        sort:     Annotated[Sort | None, Query()] = None,
    ) -> BillPage: ...

    @operation.get("/{congress}/{bill_type}", next_page=next_link)
    def by_type(
        self,
        congress:  Annotated[int, Path()],
        bill_type: Annotated[BillType, Path()],
        offset:    Annotated[int, Query()]        = 0,
        limit:     Annotated[int, Query()]        = 20,
        sort:      Annotated[Sort | None, Query()] = None,
    ) -> BillPage: ...


class HouseBills(AsyncNamespace[BillPage]):
    """Bills of one type, fixed by the mount, in a Congress a caller binds.

    The mount path holds ``{congress}`` and ``{bill_type}``, so an
    operation declares only what a caller still has to say.

    Examples
    --------
    .. code-block:: python

        house = congress.house_bills.bind(congress=119)
        bill  = await house.retrieve(1)
    """

    @resource(path="/{bill_number}/actions")
    def actions(self) -> Listing[ActionsPage]: ...

    @operation.get("/", next_page=next_link)
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> BillPage: ...

    @operation.get(
        "/{bill_number}",
        response = BillResponse,
        unwrap   = attrgetter("bill"),
    )
    def retrieve(self, bill_number: Annotated[int, Path()]) -> Bill: ...


class Laws(AsyncNamespace[BillPage]):
    """Enacted laws, which the API serves as bills under another path.

    A law is a bill that passed, so the response shape is identical and
    `BillPage` is reused unchanged. Only the mount path and the type
    vocabulary differ.
    """

    @operation.get("/{congress}", next_page=next_link)
    def by_congress(
        self,
        congress: Annotated[int, Path()],
        offset:   Annotated[int, Query()] = 0,
        limit:    Annotated[int, Query()] = 20,
    ) -> BillPage: ...

    @operation.get("/{congress}/{law_type}", next_page=next_link)
    def by_type(
        self,
        congress: Annotated[int, Path()],
        law_type: Annotated[LawType, Path()],
        offset:   Annotated[int, Query()] = 0,
        limit:    Annotated[int, Query()] = 20,
    ) -> BillPage: ...

    @operation.get(
        "/{congress}/{law_type}/{law_number}",
        response = BillResponse,
        unwrap   = attrgetter("bill"),
    )
    def retrieve(
        self,
        congress:   Annotated[int, Path()],
        law_type:   Annotated[LawType, Path()],
        law_number: Annotated[int, Path()],
    ) -> Bill: ...


# ── Amendments ───────────────────────────────────────────────────────────────

class AmendmentItem(AsyncResource[Amendment]):
    """One identified amendment and its own sub-resources."""

    PATH = "/{congress}/{amendment_type}/{amendment_number}"

    @resource(path="/actions")
    def actions(self) -> Listing[ActionsPage]: ...

    @resource(path="/cosponsors")
    def cosponsors(self) -> Listing[CosponsorsResponse]: ...

    @operation.get(
        "/",
        response = AmendmentResponse,
        unwrap   = attrgetter("amendment"),
    )
    def retrieve(
        self,
        congress:         Annotated[int, Path()],
        amendment_type:   Annotated[AmendmentType, Path()],
        amendment_number: Annotated[int, Path()],
    ) -> Amendment: ...


class Amendments(AsyncNamespace[AmendmentPage]):
    """Amendments, filtered by Congress and type."""

    @resource()
    def item(self) -> AmendmentItem: ...

    @operation.get("/", next_page=next_link)
    def list(
        self,
        offset: Annotated[int, Query()]        = 0,
        limit:  Annotated[int, Query()]        = 20,
        sort:   Annotated[Sort | None, Query()] = None,
    ) -> AmendmentPage: ...

    @operation.get("/{congress}", next_page=next_link)
    def by_congress(
        self,
        congress: Annotated[int, Path()],
        offset:   Annotated[int, Query()] = 0,
        limit:    Annotated[int, Query()] = 20,
    ) -> AmendmentPage: ...

    @operation.get("/{congress}/{amendment_type}", next_page=next_link)
    def by_type(
        self,
        congress:       Annotated[int, Path()],
        amendment_type: Annotated[AmendmentType, Path()],
        offset:         Annotated[int, Query()] = 0,
        limit:          Annotated[int, Query()] = 20,
    ) -> AmendmentPage: ...


# ── Members ──────────────────────────────────────────────────────────────────

class MemberItem(AsyncResource[Member]):
    """One identified member and their legislation."""

    PATH = "/{bioguide_id}"

    @resource(path="/sponsored-legislation")
    def sponsored(self) -> Listing[SponsoredItemPage]: ...

    @resource(path="/cosponsored-legislation")
    def cosponsored(self) -> Listing[SponsoredItemPage]: ...

    @operation.get(
        "/",
        response = MemberResponse,
        unwrap   = attrgetter("member"),
    )
    def retrieve(
        self,
        bioguide_id: Annotated[str, Path()],
    ) -> Member: ...


class Members(AsyncNamespace[MemberPage]):
    """Members of Congress, past and present.

    Two of these routes resolve similar-looking paths -- ``/member/{id}``
    and ``/member/congress/{congress}`` -- which is legitimate because a
    client resolves the operation a caller named rather than matching an
    incoming URL.
    """

    @resource()
    def item(self) -> MemberItem: ...

    @operation.get("/", next_page=next_link)
    def list(
        self,
        offset:         Annotated[int, Query()]         = 0,
        limit:          Annotated[int, Query()]         = 20,
        current_member: Annotated[bool | None, Query(alias="currentMember")] = None,
    ) -> MemberPage:
        """List members.

        Parameters
        ----------
        current_member
            True restricts the listing to members now serving. `None`
            omits the filter, which the API documents as the way to get
            the most complete historical data.
        """
        ...

    @operation.get("/congress/{congress}", next_page=next_link)
    def by_congress(
        self,
        congress:       Annotated[int, Path()],
        offset:         Annotated[int, Query()]         = 0,
        limit:          Annotated[int, Query()]         = 20,
        current_member: Annotated[bool | None, Query(alias="currentMember")] = None,
    ) -> MemberPage: ...

    @operation.get("/{state_code}", next_page=next_link)
    def by_state(
        self,
        state_code: Annotated[str, Path()],
        offset:     Annotated[int, Query()] = 0,
        limit:      Annotated[int, Query()] = 20,
    ) -> MemberPage: ...

    @operation.get("/{state_code}/{district}", next_page=next_link)
    def by_district(
        self,
        state_code: Annotated[str, Path()],
        district:   Annotated[int, Path()],
        offset:     Annotated[int, Query()] = 0,
        limit:      Annotated[int, Query()] = 20,
    ) -> MemberPage: ...


# ── Congresses ───────────────────────────────────────────────────────────────

class Congresses(AsyncNamespace[CongressPage]):
    """The Congresses themselves, and their sessions.

    The API does not filter this collection at the list level, so
    `list` takes paging parameters and nothing else.
    """

    @operation.get("/", next_page=next_link)
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> CongressPage: ...

    @operation.get(
        "/current",
        response = CongressResponse,
        unwrap   = attrgetter("congress"),
    )
    def current(self) -> Congress:
        """Return the Congress now sitting.

        A literal path segment sharing its position with
        `retrieve`'s ``{congress}`` placeholder. Both are declared, and
        naming the operation is what picks between them.
        """
        ...

    @operation.get(
        "/{congress}",
        response = CongressResponse,
        unwrap   = attrgetter("congress"),
    )
    def retrieve(
        self,
        congress: Annotated[int, Path()],
    ) -> Congress: ...


# ── The Client ───────────────────────────────────────────────────────────────

class AsyncCongress(AsyncClient):
    """The Congress.gov API.

    Every operation is a read, and every one costs against an hourly
    allowance, documented as `HOURLY_ALLOWANCE` requests. Pass a
    `RateLimitTracker` as `on_response` to read the one a key really has.

    Attributes
    ----------
    ERRORS : `ClassVar[Mapping[int, ErrorRule]]`
        Overrides 403, which this API uses for authentication failures
        rather than for a genuine permission refusal.

    Examples
    --------
    .. code-block:: python

        async with AsyncCongress(api_key=key) as congress:
            page = await congress.bills.list(limit=5)
            bill = await congress.bills.item.retrieve(119, BillType.HR, 1)
            acts = await congress.bills.item.bind(
                congress    = 119,
                bill_type   = BillType.HR,
                bill_number = 1,
            ).actions.list()
    """

    HOST    = HOST
    ADAPTER = PydanticAdapter

    # format=json on every request: the API serves XML by default.
    QUERY_PARAMS = {"format": "json"}

    ERROR_BASE = CongressError
    ERRORS     = {403: AuthenticationError}

    def __init__(self, api_key: str, **options: Unpack[ClientOptions]) -> None:
        """Build a client authenticated with `api_key`.

        Parameters
        ----------
        api_key
            An api.data.gov key. Sent as ``X-Api-Key`` rather than as an
            ``api_key`` query parameter, which the API also accepts: a
            header stays out of logs and out of a pagination link the
            API echoes back.
        """
        super().__init__(
            auth = ApiKeyAuth(api_key, name="X-Api-Key", location="header"),
            **options,
        )

    @staticmethod
    def error_message(body: Any) -> str | None:
        """Return the message, which the API and its gateway shape apart."""
        error        = body["error"]
        message: str = error if isinstance(error, str) else error["message"]
        return message

    @namespace(path="/v3/bill")
    def bills(self) -> Bills: ...

    @namespace(
        path      = "/v3/bill/{congress}/{bill_type}",
        bill_type = BillType.HR,
    )
    def house_bills(self) -> HouseBills: ...

    @namespace(path="/v3/law")
    def laws(self) -> Laws: ...

    @namespace(path="/v3/amendment")
    def amendments(self) -> Amendments: ...

    @namespace(path="/v3/member")
    def members(self) -> Members: ...

    @namespace(path="/v3/congress")
    def congresses(self) -> Congresses: ...
