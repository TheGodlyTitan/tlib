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

``docs/reference/congress.md`` records the contract. Nothing here sends a
request without a key, and the tests drive it through a mock transport.
"""
from __future__ import annotations
from typing import Annotated

from endpoint import (
    PydanticAdapter,
    AsyncNamespace,
    async_operation,
    AsyncResource,
    AsyncClient,
    ApiKeyAuth,
    namespace,
    OpMethod,
    resource,
    Query,
    Path,
)

from .errors import (
    CongressNotFoundError,
    RateLimitedError,
    ApiKeyError,
)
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
    BillType,
    LawType,
)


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


# ── Bill Sub-Resources ───────────────────────────────────────────────────────

# Each is mounted under a bill's identity triple, so none of them restates
# those three parameters in its own PATH -- the mount supplies them.

class Actions(AsyncResource[ActionsPage]):
    """The actions taken on one bill."""

    PATH = "/actions"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> ActionsPage: ...


class Cosponsors(AsyncResource[CosponsorsResponse]):
    """The members cosponsoring one bill."""

    PATH = "/cosponsors"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> CosponsorsResponse: ...


class Summaries(AsyncResource[SummariesResponse]):
    """The written summaries of one bill."""

    PATH = "/summaries"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> SummariesResponse: ...


class Titles(AsyncResource[TitlesResponse]):
    """The titles of one bill."""

    PATH = "/titles"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> TitlesResponse: ...


class TextVersions(AsyncResource[TextResponse]):
    """The published text versions of one bill.

    Mounted at ``/text`` and answering with a ``textVersions`` key. The
    path and the key disagree, which is why the model declares the key
    rather than the route implying it.
    """

    PATH = "/text"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> TextResponse: ...


class Subjects(AsyncResource[SubjectsPage]):
    """The legislative subjects assigned to one bill."""

    PATH = "/subjects"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> SubjectsPage: ...


class RelatedBills(AsyncResource[RelatedBillPage]):
    """The bills related to one bill."""

    PATH = "/relatedbills"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> RelatedBillPage: ...


class Committees(AsyncResource[CommitteePage]):
    """The committees one bill was referred to."""

    PATH = "/committees"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> CommitteePage: ...


class BillAmendments(AsyncResource[AmendmentPage]):
    """The amendments offered to one bill."""

    PATH = "/amendments"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> AmendmentPage: ...


# ── Bills ────────────────────────────────────────────────────────────────────

class BillItem(AsyncResource[BillResponse]):
    """One identified bill and everything hanging beneath it.

    Reached through `Bills.item`, which supplies the identity triple. The
    eight sub-resources mount here rather than on `Bills` so that they
    are only reachable once a bill is actually identified.
    """

    PATH = "/{congress}/{bill_type}/{bill_number}"

    @resource()
    def actions(self) -> Actions: ...

    @resource()
    def cosponsors(self) -> Cosponsors: ...

    @resource()
    def summaries(self) -> Summaries: ...

    @resource()
    def titles(self) -> Titles: ...

    @resource()
    def text(self) -> TextVersions: ...

    @resource()
    def subjects(self) -> Subjects: ...

    @resource()
    def related(self) -> RelatedBills: ...

    @resource()
    def committees(self) -> Committees: ...

    @resource()
    def amendments(self) -> BillAmendments: ...

    @async_operation(OpMethod.GET, "/")
    def retrieve(
        self,
        congress:    Annotated[int, Path()],
        bill_type:   Annotated[BillType, Path()],
        bill_number: Annotated[int, Path()],
    ) -> BillResponse: ...


class Bills(AsyncNamespace[BillPage]):
    """Bills and resolutions, filtered by Congress and type.

    The API narrows this collection by path rather than by query: the
    same listing operation serves ``/bill``, ``/bill/{congress}`` and
    ``/bill/{congress}/{billType}`` at three different depths, so each
    is a separate operation rather than one with optional parameters.
    """

    @resource()
    def item(self) -> BillItem: ...

    @resource(path="/{congress}/{bill_type}/{bill_number}/actions")
    def actions(self) -> Actions: ...

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset:         Annotated[int, Query()]        = 0,
        limit:          Annotated[int, Query()]        = 20,
        sort:           Annotated[str | None, Query()] = None,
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
            ``updateDate+asc`` or ``updateDate+desc``. `Sort` in
            ``sorting.py`` builds these.
        from_date_time, to_date_time
            An ISO 8601 instant with a ``Z`` suffix, such as
            ``2026-01-01T00:00:00Z``. `None` leaves the bound open.
        """
        ...

    @async_operation(OpMethod.GET, "/{congress}")
    def by_congress(
        self,
        congress: Annotated[int, Path()],
        offset:   Annotated[int, Query()]        = 0,
        limit:    Annotated[int, Query()]        = 20,
        sort:     Annotated[str | None, Query()] = None,
    ) -> BillPage: ...

    @async_operation(OpMethod.GET, "/{congress}/{bill_type}")
    def by_type(
        self,
        congress:  Annotated[int, Path()],
        bill_type: Annotated[BillType, Path()],
        offset:    Annotated[int, Query()]        = 0,
        limit:     Annotated[int, Query()]        = 20,
        sort:      Annotated[str | None, Query()] = None,
    ) -> BillPage: ...


class HouseBills(AsyncNamespace[BillPage]):
    """Bills of one Congress and type, both fixed by the mount.

    The mount path holds ``{congress}`` and ``{bill_type}``, so an
    operation declares only what a caller still has to say.
    """

    @resource(path="/{bill_number}/actions")
    def actions(self) -> Actions: ...

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> BillPage: ...

    @async_operation(OpMethod.GET, "/{bill_number}")
    def retrieve(self, bill_number: Annotated[int, Path()]) -> BillResponse: ...


class Laws(AsyncNamespace[BillPage]):
    """Enacted laws, which the API serves as bills under another path.

    A law is a bill that passed, so the response shape is identical and
    `BillPage` is reused unchanged. Only the mount path and the type
    vocabulary differ.
    """

    @async_operation(OpMethod.GET, "/{congress}")
    def by_congress(
        self,
        congress: Annotated[int, Path()],
        offset:   Annotated[int, Query()] = 0,
        limit:    Annotated[int, Query()] = 20,
    ) -> BillPage: ...

    @async_operation(OpMethod.GET, "/{congress}/{law_type}")
    def by_type(
        self,
        congress: Annotated[int, Path()],
        law_type: Annotated[LawType, Path()],
        offset:   Annotated[int, Query()] = 0,
        limit:    Annotated[int, Query()] = 20,
    ) -> BillPage: ...

    @async_operation(OpMethod.GET, "/{congress}/{law_type}/{law_number}")
    def retrieve(
        self,
        congress:   Annotated[int, Path()],
        law_type:   Annotated[LawType, Path()],
        law_number: Annotated[int, Path()],
    ) -> BillResponse: ...


# ── Amendments ───────────────────────────────────────────────────────────────

class AmendmentItem(AsyncResource[AmendmentResponse]):
    """One identified amendment and its own sub-resources."""

    PATH = "/{congress}/{amendment_type}/{amendment_number}"

    @resource()
    def actions(self) -> Actions: ...

    @resource()
    def cosponsors(self) -> Cosponsors: ...

    @async_operation(OpMethod.GET, "/")
    def retrieve(
        self,
        congress:         Annotated[int, Path()],
        amendment_type:   Annotated[AmendmentType, Path()],
        amendment_number: Annotated[int, Path()],
    ) -> AmendmentResponse: ...


class Amendments(AsyncNamespace[AmendmentPage]):
    """Amendments, filtered by Congress and type."""

    @resource()
    def item(self) -> AmendmentItem: ...

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()]        = 0,
        limit:  Annotated[int, Query()]        = 20,
        sort:   Annotated[str | None, Query()] = None,
    ) -> AmendmentPage: ...

    @async_operation(OpMethod.GET, "/{congress}")
    def by_congress(
        self,
        congress: Annotated[int, Path()],
        offset:   Annotated[int, Query()] = 0,
        limit:    Annotated[int, Query()] = 20,
    ) -> AmendmentPage: ...

    @async_operation(OpMethod.GET, "/{congress}/{amendment_type}")
    def by_type(
        self,
        congress:       Annotated[int, Path()],
        amendment_type: Annotated[AmendmentType, Path()],
        offset:         Annotated[int, Query()] = 0,
        limit:          Annotated[int, Query()] = 20,
    ) -> AmendmentPage: ...


# ── Members ──────────────────────────────────────────────────────────────────

class SponsoredLegislation(AsyncResource[SponsoredItemPage]):
    """The legislation one member sponsored."""

    PATH = "/sponsored-legislation"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> SponsoredItemPage: ...


class CosponsoredLegislation(AsyncResource[SponsoredItemPage]):
    """The legislation one member cosponsored."""

    PATH = "/cosponsored-legislation"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> SponsoredItemPage: ...


class MemberItem(AsyncResource[MemberResponse]):
    """One identified member and their legislation."""

    PATH = "/{bioguide_id}"

    @resource()
    def sponsored(self) -> SponsoredLegislation: ...

    @resource()
    def cosponsored(self) -> CosponsoredLegislation: ...

    @async_operation(OpMethod.GET, "/")
    def retrieve(
        self,
        bioguide_id: Annotated[str, Path()],
    ) -> MemberResponse: ...


class Members(AsyncNamespace[MemberPage]):
    """Members of Congress, past and present.

    Two of these routes resolve similar-looking paths -- ``/member/{id}``
    and ``/member/congress/{congress}`` -- which is legitimate because a
    client resolves the operation a caller named rather than matching an
    incoming URL.
    """

    @resource()
    def item(self) -> MemberItem: ...

    @async_operation(OpMethod.GET, "/")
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

    @async_operation(OpMethod.GET, "/congress/{congress}")
    def by_congress(
        self,
        congress:       Annotated[int, Path()],
        offset:         Annotated[int, Query()]         = 0,
        limit:          Annotated[int, Query()]         = 20,
        current_member: Annotated[bool | None, Query(alias="currentMember")] = None,
    ) -> MemberPage: ...

    @async_operation(OpMethod.GET, "/{state_code}")
    def by_state(
        self,
        state_code: Annotated[str, Path()],
        offset:     Annotated[int, Query()] = 0,
        limit:      Annotated[int, Query()] = 20,
    ) -> MemberPage: ...

    @async_operation(OpMethod.GET, "/{state_code}/{district}")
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

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        offset: Annotated[int, Query()] = 0,
        limit:  Annotated[int, Query()] = 20,
    ) -> CongressPage: ...

    @async_operation(OpMethod.GET, "/current")
    def current(self) -> CongressResponse:
        """Return the Congress now sitting.

        A literal path segment sharing its position with
        `retrieve`'s ``{congress}`` placeholder. Both are declared, and
        naming the operation is what picks between them.
        """
        ...

    @async_operation(OpMethod.GET, "/{congress}")
    def retrieve(
        self,
        congress: Annotated[int, Path()],
    ) -> CongressResponse: ...


# ── The Client ───────────────────────────────────────────────────────────────

class AsyncCongress(AsyncClient):
    """The Congress.gov API.

    Every operation is a read, and every one costs against an hourly
    allowance of `HOURLY_ALLOWANCE` requests. Pass a `RateLimitTracker`
    as `on_response` to watch it.

    Attributes
    ----------
    ERRORS : `ClassVar[Mapping[int, type[HTTPStatusError]]]`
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

    ERRORS = {
        403: ApiKeyError,
        404: CongressNotFoundError,
        429: RateLimitedError,
    }

    def __init__(self, api_key: str, **options: object) -> None:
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
            **options,  # type: ignore[arg-type]
        )

    @namespace(path="/v3/bill")
    def bills(self) -> Bills: ...

    @namespace(
        path      = "/v3/bill/{congress}/{bill_type}",
        congress  = 119,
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
