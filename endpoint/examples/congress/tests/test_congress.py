"""Runs the Congress.gov wrapper against fixtures shaped like the live API.

Asserts the paths, query parameters and decoded models the wrapper
actually produces. No network, no key.
"""
from __future__ import annotations
import asyncio

import pytest

from endpoint import (
    AuthenticationError,
    RequestValidationError,
    InternalServerError,
    BadRequestError,
    DefinitionError,
    PaginationError,
    NotFoundError,
    RateLimitError,
)
from endpoint.testing import (
    uncalled_operations,
    AsyncMockTransport,
    Route,
)

from congress.client import AsyncCongress, MAX_PAGE_SIZE
from congress.errors import CongressError
from congress.models import (
    AmendmentType,
    LawType,
    CongressPage,
    BillPage,
    BillType,
    Page,
    Bill,
)
from congress.ratelimit import RateLimitTracker, RateLimit
from congress.sorting import Direction, SortField, Sort

from . import fixtures as fx


V3 = "/v3"


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def transport():
    return AsyncMockTransport([
        Route.json("GET", f"{V3}/bill",                   fx.BILL_PAGE_1),
        Route.json("GET", f"{V3}/bill/119",               fx.BILL_PAGE_1),
        Route.json("GET", f"{V3}/bill/119/hr",            fx.BILL_PAGE_1),
        Route.json("GET", f"{V3}/bill/119/hr/1",          fx.BILL_DETAIL),
        Route.json("GET", f"{V3}/bill/119/hr/1/actions",  fx.ACTIONS_PAGE),
        Route.json("GET", f"{V3}/bill/119/hr/1/cosponsors", fx.COSPONSORS_PAGE),
        Route.json("GET", f"{V3}/bill/119/hr/1/summaries", fx.SUMMARIES_PAGE),
        Route.json("GET", f"{V3}/bill/119/hr/1/titles",   fx.TITLES_PAGE),
        Route.json("GET", f"{V3}/bill/119/hr/1/text",     fx.TEXT_PAGE),
        Route.json("GET", f"{V3}/bill/119/hr/1/subjects", fx.SUBJECTS_PAGE),
        Route.json("GET", f"{V3}/bill/119/hr/1/relatedbills", fx.RELATED_PAGE),
        Route.json("GET", f"{V3}/bill/119/hr/1/committees", fx.COMMITTEES_PAGE),
        Route.json("GET", f"{V3}/bill/119/hr/1/amendments", fx.AMENDMENTS_PAGE),
        Route.json("GET", f"{V3}/law/119",                fx.BILL_PAGE_1),
        Route.json("GET", f"{V3}/law/119/pub",            fx.BILL_PAGE_1),
        Route.json("GET", f"{V3}/law/119/pub/1",          fx.BILL_DETAIL),
        Route.json("GET", f"{V3}/amendment",              fx.AMENDMENTS_PAGE),
        Route.json("GET", f"{V3}/amendment/119",          fx.AMENDMENTS_PAGE),
        Route.json("GET", f"{V3}/amendment/119/hamdt",    fx.AMENDMENTS_PAGE),
        Route.json("GET", f"{V3}/amendment/119/hamdt/1",  fx.AMENDMENT_DETAIL),
        Route.json(
            "GET", f"{V3}/amendment/119/hamdt/1/actions", fx.ACTIONS_PAGE,
        ),
        Route.json(
            "GET",
            f"{V3}/amendment/119/hamdt/1/cosponsors",
            fx.COSPONSORS_PAGE,
        ),
        Route.json("GET", f"{V3}/member",                 fx.MEMBER_PAGE),
        Route.json("GET", f"{V3}/member/S001176",         fx.MEMBER_DETAIL),
        Route.json(
            "GET",
            f"{V3}/member/S001176/sponsored-legislation",
            fx.SPONSORED_PAGE,
        ),
        Route.json(
            "GET",
            f"{V3}/member/S001176/cosponsored-legislation",
            fx.COSPONSORED_PAGE,
        ),
        Route.json("GET", f"{V3}/member/congress/119",    fx.MEMBER_PAGE),
        Route.json("GET", f"{V3}/member/LA",              fx.MEMBER_PAGE),
        Route.json("GET", f"{V3}/member/LA/1",            fx.MEMBER_PAGE),
        Route.json("GET", f"{V3}/congress",               fx.CONGRESS_PAGE),
        Route.json("GET", f"{V3}/congress/current",       fx.CONGRESS_DETAIL),
        Route.json("GET", f"{V3}/congress/119",           fx.CONGRESS_DETAIL),
    ])


@pytest.fixture
def client(transport):
    return AsyncCongress(api_key="test-key", transport=transport)


def bill_item(client):
    """Return the bill item resource bound to HR 1 of the 119th."""
    return client.bills.item.bind(
        congress    = 119,
        bill_type   = BillType.HR,
        bill_number = 1,
    )


def amendment_item(client):
    """Return the amendment item resource bound to House amendment 1."""
    return client.amendments.item.bind(
        congress         = 119,
        amendment_type   = AmendmentType.HAMDT,
        amendment_number = 1,
    )


def member_item(client):
    """Return one member's resource."""
    return client.members.item.bind(bioguide_id="S001176")


# ── Documented Routes ───────────────────────────────────────────────────────

HAMDT = AmendmentType.HAMDT


CALLS = [
    (lambda cg: cg.bills.list(),                "/bill"),
    (lambda cg: cg.house_bills.bind(congress=119).list(), "/bill/119/hr"),
    (lambda cg: cg.house_bills.bind(congress=119).retrieve(1),
     "/bill/119/hr/1"),
    (lambda cg: cg.laws.by_congress(119),       "/law/119"),
    (lambda cg: cg.laws.by_type(119, LawType.PUBLIC), "/law/119/pub"),
    (lambda cg: cg.laws.retrieve(119, LawType.PUBLIC, 1), "/law/119/pub/1"),
    (lambda cg: cg.amendments.list(),           "/amendment"),
    (lambda cg: cg.amendments.by_congress(119), "/amendment/119"),
    (lambda cg: cg.amendments.by_type(119, HAMDT), "/amendment/119/hamdt"),
    (lambda cg: cg.amendments.item.retrieve(119, HAMDT, 1),
     "/amendment/119/hamdt/1"),
    (lambda cg: amendment_item(cg).actions.list(),
     "/amendment/119/hamdt/1/actions"),
    (lambda cg: amendment_item(cg).cosponsors.list(),
     "/amendment/119/hamdt/1/cosponsors"),
    (lambda cg: cg.members.list(),              "/member"),
    (lambda cg: cg.members.by_state("LA"),      "/member/LA"),
    (lambda cg: cg.members.by_district("LA", 1), "/member/LA/1"),
    (lambda cg: cg.congresses.list(),           "/congress"),
    (lambda cg: cg.bills.by_congress(119),      "/bill/119"),
    (lambda cg: cg.bills.by_type(119, BillType.HR), "/bill/119/hr"),
    (lambda cg: bill_item(cg).retrieve(),       "/bill/119/hr/1"),
    (lambda cg: bill_item(cg).actions.list(),   "/bill/119/hr/1/actions"),
    (lambda cg: bill_item(cg).cosponsors.list(), "/bill/119/hr/1/cosponsors"),
    (lambda cg: bill_item(cg).summaries.list(), "/bill/119/hr/1/summaries"),
    (lambda cg: bill_item(cg).titles.list(),    "/bill/119/hr/1/titles"),
    (lambda cg: bill_item(cg).text.list(),      "/bill/119/hr/1/text"),
    (lambda cg: bill_item(cg).subjects.list(),  "/bill/119/hr/1/subjects"),
    (lambda cg: bill_item(cg).related.list(),   "/bill/119/hr/1/relatedbills"),
    (lambda cg: bill_item(cg).committees.list(), "/bill/119/hr/1/committees"),
    (lambda cg: bill_item(cg).amendments.list(), "/bill/119/hr/1/amendments"),
    (lambda cg: cg.house_bills.actions.bind(
        congress=119, bill_number=1).list(),    "/bill/119/hr/1/actions"),
    (lambda cg: cg.members.item.retrieve("S001176"), "/member/S001176"),
    (lambda cg: cg.members.by_congress(119),    "/member/congress/119"),
    (lambda cg: member_item(cg).sponsored.list(),
     "/member/S001176/sponsored-legislation"),
    (lambda cg: member_item(cg).cosponsored.list(),
     "/member/S001176/cosponsored-legislation"),
    (lambda cg: cg.congresses.current(),        "/congress/current"),
    (lambda cg: cg.congresses.retrieve(119),    "/congress/119"),
]
"""A call for every operation, and the path the API documents for it."""


@pytest.mark.parametrize("call, expected", CALLS)
def test_an_operation_resolves_its_documented_path(
    client, transport, call, expected,
):
    run(call(client))
    assert transport.last.path == f"{V3}{expected}"


def test_no_operation_is_left_uncalled(client):
    async def go():
        for call, _ in CALLS:
            await call(client)

    run(go())
    assert uncalled_operations(client) == []


def test_bill_narrowing_by_path(client, transport):
    async def go():
        await client.bills.by_congress(119)
        first = transport.last.path
        await client.bills.by_type(119, BillType.HR)
        return first, transport.last.path

    by_congress, by_type = run(go())
    assert by_congress == f"{V3}/bill/119"
    assert by_type     == f"{V3}/bill/119/hr"


def test_bill_detail_resolves(client, transport):
    async def go():
        return await client.bills.item.retrieve(119, BillType.HR, 1)

    got = run(go())
    assert transport.last.path == f"{V3}/bill/119/hr/1"
    assert got.title    == "Lower Energy Costs Act"
    assert got.citation == "HR 1"


@pytest.mark.parametrize("name, segment", [
    ("actions",    "actions"),
    ("cosponsors", "cosponsors"),
    ("summaries",  "summaries"),
    ("titles",     "titles"),
    ("text",       "text"),
    ("subjects",   "subjects"),
    ("related",    "relatedbills"),
    ("committees", "committees"),
    ("amendments", "amendments"),
])
def test_every_bill_sub_resource_resolves(client, transport, name, segment):
    async def go():
        return await getattr(bill_item(client), name).list()

    run(go())
    assert transport.last.path == f"{V3}/bill/119/hr/1/{segment}"


def test_member_sub_resources_resolve(client, transport):
    async def go():
        member = client.members.item.bind(bioguide_id="S001176")
        await member.sponsored.list()
        first = transport.last.path
        await member.cosponsored.list()
        return first, transport.last.path

    sponsored, cosponsored = run(go())
    assert sponsored   == f"{V3}/member/S001176/sponsored-legislation"
    assert cosponsored == f"{V3}/member/S001176/cosponsored-legislation"


def test_similar_member_paths_stay_distinct(client, transport):
    """``/member/{id}`` and ``/member/congress/{n}`` share a shape."""
    async def go():
        await client.members.item.retrieve("S001176")
        by_id = transport.last.path
        await client.members.by_congress(119)
        return by_id, transport.last.path

    by_id, by_congress = run(go())
    assert by_id       == f"{V3}/member/S001176"
    assert by_congress == f"{V3}/member/congress/119"


def test_a_literal_segment_beats_a_placeholder_sibling(client, transport):
    async def go():
        await client.congresses.current()
        current = transport.last.path
        await client.congresses.retrieve(119)
        return current, transport.last.path

    current, numbered = run(go())
    assert current  == f"{V3}/congress/current"
    assert numbered == f"{V3}/congress/119"


# ── One Declaration, Two Mounts ─────────────────────────────────────────────

def test_laws_reuse_the_bill_page_model(client, transport):
    """A law is a passed bill, so the response model is the same one."""
    async def go():
        return await client.laws.by_type(119, LawType.PUBLIC)

    page = run(go())
    assert transport.last.path == f"{V3}/law/119/pub"
    assert isinstance(page, BillPage)
    assert isinstance(page.items[0], Bill)


def test_actions_mount_under_both_bills_and_amendments(client, transport):
    """One `Actions` class, two parents with different identity triples."""
    async def go():
        await bill_item(client).actions.list()
        first = transport.last.path
        await amendment_item(client).actions.list()
        return first, transport.last.path

    assert run(go()) == (
        f"{V3}/bill/119/hr/1/actions", f"{V3}/amendment/119/hamdt/1/actions",
    )


# ── Query Parameters ────────────────────────────────────────────────────────

def test_format_json_is_sent_on_every_request(client, transport):
    async def go():
        return await client.bills.list()

    run(go())
    assert transport.last.query_map["format"] == ["json"]


def test_paging_parameters_are_sent(client, transport):
    async def go():
        return await client.bills.list(offset=40, limit=MAX_PAGE_SIZE)

    run(go())
    assert transport.last.query_map["offset"] == ["40"]
    assert transport.last.query_map["limit"]  == ["250"]


def test_a_sort_value_containing_a_space_survives(client, transport):
    async def go():
        return await client.bills.list(sort=Sort.newest())

    run(go())
    assert transport.last.query_map["sort"] == ["updateDate desc"]


def test_aliased_parameters_use_their_wire_names(client, transport):
    async def go():
        return await client.bills.list(
            from_date_time = "2026-01-01T00:00:00Z",
            to_date_time   = "2026-12-01T00:00:00Z",
        )

    run(go())
    sent = transport.last.query_map
    assert sent["fromDateTime"] == ["2026-01-01T00:00:00Z"]
    assert sent["toDateTime"]   == ["2026-12-01T00:00:00Z"]
    assert "from_date_time" not in sent


def test_a_boolean_filter_renders_lowercase(client, transport):
    async def go():
        return await client.members.list(current_member=True)

    run(go())
    assert transport.last.query_map["currentMember"] == ["true"]


def test_an_omitted_filter_is_not_sent(client, transport):
    async def go():
        return await client.members.list()

    run(go())
    assert "currentMember" not in transport.last.query_map


# ── Envelopes ───────────────────────────────────────────────────────────────

def test_a_list_envelope_decodes_with_its_plural_key(client):
    async def go():
        return await client.bills.list()

    page = run(go())
    assert page.pagination.count == 3
    assert len(page) == 1
    assert page.items[0].title == "Water Cyber Shield Act of 2026"


def test_the_request_echo_is_decoded(client):
    async def go():
        return await client.bills.list()

    page = run(go())
    assert page.request is not None
    assert page.request.content_type == "application/json"


def test_camel_case_fields_arrive_under_snake_case_names(client):
    async def go():
        return await client.bills.list()

    bill = run(go()).items[0]
    assert bill.origin_chamber             == "House"
    assert bill.update_date_including_text == "2026-12-05"
    assert bill.introduced_date            == "2026-12-04"


def test_an_uppercase_bill_type_coerces_to_the_enum(client):
    async def go():
        return await client.bills.list()

    bill = run(go()).items[0]
    assert bill.type is BillType.HR
    assert bill.citation == "HR 11241"


def test_the_text_endpoint_keys_its_collection_text_versions(client):
    """The path says ``/text``; the body says ``textVersions``."""
    async def go():
        return await bill_item(client).text.list()

    page = run(go())
    assert len(page.items) == 1
    assert page.items[0].type == "Engrossed in House"
    assert len(page.items[0].formats) == 2


def test_subjects_are_nested_two_levels_deep(client):
    async def go():
        return await bill_item(client).subjects.list()

    page = run(go())
    assert [subject.name for subject in page.items] == [
        "Energy",
        "Oil and gas",
    ]


def test_cosponsors_carry_their_extra_withdrawn_count(client):
    async def go():
        return await bill_item(client).cosponsors.list()

    page = run(go())
    assert page.pagination.count == 1
    assert page.pagination.count_including_withdrawn == 2
    assert page.items[0].is_original_cosponsor is True


def test_a_page_that_names_no_items_says_so():
    with pytest.raises(NotImplementedError, match="Unnamed"):
        type("Unnamed", (Page[Bill],), {})().items


def test_member_terms_read_from_either_shape(client):
    """A list nests terms under ``item``; a detail returns a flat list."""
    async def go():
        listed   = await client.members.list()
        detailed = await client.members.item.retrieve("S001176")
        return listed.items[0], detailed

    from_list, from_detail = run(go())
    assert len(from_list.served_terms)   == 1
    assert len(from_detail.served_terms) == 1
    assert from_detail.served_terms[0].state_code == "LA"


def test_sponsored_and_cosponsored_share_one_page_model(client):
    async def go():
        member = client.members.item.bind(bioguide_id="S001176")
        return (
            await member.sponsored.list(),
            await member.cosponsored.list(),
        )

    sponsored, cosponsored = run(go())
    assert sponsored.items[0].type   == "HR"
    assert cosponsored.items[0].type == "S"


def test_sessions_decode_on_a_congress(client):
    async def go():
        return await client.congresses.current()

    got      = run(go())
    sessions = got.sessions
    assert got.number == 119
    assert len(sessions) == 2
    assert sessions[0].chamber == "Senate"


# ── Authentication ──────────────────────────────────────────────────────────

def test_the_key_is_sent_as_a_header(client, transport):
    async def go():
        return await client.bills.list()

    run(go())
    assert transport.last.headers["X-Api-Key"] == "test-key"
    assert "api_key" not in transport.last.query_map


def test_the_key_never_appears_in_a_repr(client):
    assert "test-key" not in repr(client)


# ── Errors ──────────────────────────────────────────────────────────────────

def test_a_403_is_an_authentication_failure_not_a_forbidden_one(transport):
    """This API answers a bad key with 403 where most use 401."""
    transport.add(Route.json(
        "GET", f"{V3}/bill", fx.API_KEY_INVALID, status=403,
    ))
    client = AsyncCongress(api_key="wrong", transport=transport)

    async def go():
        return await client.bills.list()

    with pytest.raises(CongressError) as caught:
        run(go())

    assert caught.value.code   == "API_KEY_INVALID"
    assert caught.value.detail == fx.API_KEY_INVALID["error"]["message"]
    assert isinstance(caught.value, AuthenticationError)


@pytest.mark.parametrize("status, framework", [
    (400, BadRequestError),
    (403, AuthenticationError),
    (404, NotFoundError),
    (429, RateLimitError),
    (500, InternalServerError),
    (503, InternalServerError),
])
def test_every_failure_is_a_congress_error(transport, status, framework):
    transport.add(Route.json(
        "GET", f"{V3}/bill", fx.errors("CODE", "What went wrong"), status,
    ))
    client = AsyncCongress(api_key="k", transport=transport)
    with pytest.raises(CongressError, match="What went wrong") as caught:
        run(client.bills.list())
    assert isinstance(caught.value, framework)
    assert caught.value.code == "CODE"


@pytest.mark.parametrize("status, said", [
    (404, "No Bill matches the given query."),
    (400, "time data 'x' does not match format '%Y-%m-%dT%H:%M:%SZ'"),
])
def test_the_api_itself_sends_its_message_as_plain_text(transport, status, said):
    """Only the gateway in front of it sends a code and a message."""
    transport.add(Route.json(
        "GET", f"{V3}/bill", {"error": said, "request": {}}, status,
    ))
    client = AsyncCongress(api_key="k", transport=transport)
    with pytest.raises(CongressError) as caught:
        run(client.bills.list())
    assert caught.value.detail == said
    assert said in str(caught.value)
    assert caught.value.code is None


def test_a_missing_key_is_told_apart_by_its_code(transport):
    transport.add(Route.json(
        "GET", f"{V3}/bill", fx.API_KEY_MISSING, status=403,
    ))
    client = AsyncCongress(api_key="x", transport=transport)

    async def go():
        return await client.bills.list()

    with pytest.raises(AuthenticationError) as caught:
        run(go())

    assert isinstance(caught.value, CongressError)
    assert caught.value.code == "API_KEY_MISSING"


def test_the_client_error_map_reaches_a_nested_resource(transport):
    """`ERRORS` is declared once on the client, not on each namespace."""
    transport.add(Route.json(
        "GET",
        f"{V3}/bill/119/hr/1/actions",
        fx.errors("NOT_FOUND", "no such bill"),
        status = 404,
    ))
    client = AsyncCongress(api_key="k", transport=transport)

    async def go():
        return await bill_item(client).actions.list()

    with pytest.raises(CongressError) as caught:
        run(go())
    assert isinstance(caught.value, NotFoundError)


def test_a_rate_limit_error_reports_no_retry_after(transport):
    """api.data.gov sends no ``Retry-After``, so the field is None."""
    transport.add(Route.json(
        "GET", f"{V3}/bill", fx.OVER_RATE_LIMIT, status=429,
    ))
    client = AsyncCongress(api_key="k", transport=transport)

    async def go():
        return await client.bills.list()

    with pytest.raises(RateLimitError) as caught:
        run(go())

    assert isinstance(caught.value, CongressError)
    assert caught.value.code        == "OVER_RATE_LIMIT"
    assert caught.value.retry_after is None


def test_a_404_is_catchable_as_the_framework_error(transport):
    transport.add(Route.json(
        "GET", f"{V3}/bill/119/hr/1", fx.errors("X", "y"), status=404,
    ))
    client = AsyncCongress(api_key="k", transport=transport)

    async def go():
        return await client.bills.item.retrieve(119, BillType.HR, 1)

    with pytest.raises(NotFoundError):
        run(go())


# ── Rate-Limit Observer ─────────────────────────────────────────────────────

def test_the_observer_reads_the_allowance_headers(transport):
    transport.add(Route(
        method  = "GET",
        path    = f"{V3}/bill",
        status  = 200,
        content = b'{"bills": [], "pagination": {"count": 0}}',
        headers = {
            "content-type":          "application/json",
            "x-ratelimit-limit":     "5000",
            "x-ratelimit-remaining": "4997",
        },
    ))
    tracker = RateLimitTracker()
    client  = AsyncCongress(
        api_key     = "k",
        transport   = transport,
        on_response = tracker,
    )

    async def go():
        return await client.bills.list()

    run(go())
    assert tracker.responses          == 1
    assert tracker.current.limit      == 5000
    assert tracker.current.remaining  == 4997
    assert tracker.current.used       == 3
    assert tracker.current.is_exhausted is False


def test_the_observer_sees_a_rejected_response_too(transport):
    """A 429 is where the allowance matters most."""
    transport.add(Route(
        method  = "GET",
        path    = f"{V3}/bill",
        status  = 429,
        content = b'{"error": {"code": "OVER_RATE_LIMIT"}}',
        headers = {
            "content-type":          "application/json",
            "x-ratelimit-limit":     "5000",
            "x-ratelimit-remaining": "0",
        },
    ))
    tracker = RateLimitTracker()
    client  = AsyncCongress(
        api_key     = "k",
        transport   = transport,
        on_response = tracker,
    )

    async def go():
        return await client.bills.list()

    with pytest.raises(RateLimitError):
        run(go())

    assert tracker.responses == 1
    assert tracker.current.is_exhausted is True


def test_an_absent_header_reads_as_unknown_not_zero():
    from endpoint import Response

    reading = RateLimit.read(Response(status_code=200))
    assert reading.is_known     is False
    assert reading.is_exhausted is False
    assert reading.used         is None
    assert reading.is_below(10) is False


def test_a_non_numeric_header_reads_as_unknown():
    from endpoint import Response

    reading = RateLimit.read(Response(
        status_code = 200,
        headers     = {"x-ratelimit-remaining": "lots"},
    ))
    assert reading.is_known is False


def test_the_tracker_keeps_the_last_known_reading(transport):
    tracker = RateLimitTracker()
    client  = AsyncCongress(
        api_key     = "k",
        transport   = transport,
        on_response = tracker,
    )

    async def go():
        await client.bills.list()
        return await client.bills.list()

    run(go())
    assert tracker.responses == 2
    assert tracker.current.is_known is False


# ── Pagination ──────────────────────────────────────────────────────────────

def test_the_next_link_is_a_full_url(client):
    async def go():
        return await client.bills.list()

    page = run(go())
    assert page.has_more is True
    assert page.pagination.next.startswith("https://api.congress.gov/")


def test_following_a_next_link_sends_it_unchanged(transport):
    transport.add(Route.json(
        "GET", f"{V3}/bill", fx.BILL_PAGE_2,
    ))
    client = AsyncCongress(api_key="k", transport=transport)

    async def go():
        return await client.follow(
            "https://api.congress.gov/v3/bill?offset=1&limit=1&format=json",
            BillPage,
        )

    page = run(go())
    assert isinstance(page, BillPage)
    assert transport.last.path == f"{V3}/bill"
    assert transport.last.query_map["offset"] == ["1"]
    assert transport.last.headers["X-Api-Key"] == "k"


def test_a_followed_url_is_not_concatenated_onto_the_host(transport):
    """An absolute URL must not be appended to the configured host."""
    transport.add(Route.json("GET", f"{V3}/bill", fx.BILL_PAGE_2))
    client = AsyncCongress(api_key="k", transport=transport)

    async def go():
        return await client.follow(
            "https://api.congress.gov/v3/bill?offset=1",
            BillPage,
        )

    run(go())
    assert transport.last.url.count("https://") == 1


def test_a_cross_origin_link_is_followed_without_the_key(transport):
    """A response body may name any host; the key stays behind."""
    transport.add(Route.json("GET", "/elsewhere", {"bills": []}))
    client = AsyncCongress(api_key="secret", transport=transport)

    async def go():
        return await client.follow("https://evil.test/elsewhere", BillPage)

    run(go())
    sent = transport.last.headers
    assert "X-Api-Key" not in sent
    assert "secret" not in str(sent)


def test_walking_pages_stops_when_the_next_link_does(transport):
    transport.script(
        Route.json("GET", f"{V3}/bill", fx.BILL_PAGE_1),
        Route.json("GET", f"{V3}/bill", fx.BILL_PAGE_2),
    )
    client = AsyncCongress(api_key="k", transport=transport)

    async def go():
        return [page async for page in client.bills.list.pages(limit=1)]

    pages = run(go())
    assert len(pages) == 2
    assert pages[1].has_more is False


def test_a_walk_can_read_items_instead_of_pages(transport):
    transport.script(
        Route.json("GET", f"{V3}/bill", fx.BILL_PAGE_1),
        Route.json("GET", f"{V3}/bill", fx.BILL_PAGE_2),
    )
    client = AsyncCongress(api_key="k", transport=transport)

    async def go():
        return [bill async for bill in client.bills.list.items(limit=1)]

    bills = run(go())
    assert [bill.number for bill in bills] == ["11241", "11242"]


def test_a_runaway_traversal_is_stopped(transport):
    """A server that always supplies a next link must not loop forever."""
    transport.add(Route.json("GET", f"{V3}/bill", fx.BILL_PAGE_1))
    client = AsyncCongress(api_key="k", transport=transport)

    async def go():
        return [page async for page in client.bills.list.pages(limit=1)]

    with pytest.raises(PaginationError, match="already visited"):
        run(go())


# ── Sorting ─────────────────────────────────────────────────────────────────

def test_sort_renders_as_the_api_spells_it():
    assert str(Sort.newest()) == "updateDate desc"
    assert str(Sort.oldest()) == "updateDate asc"
    assert str(Sort(SortField.INTRODUCED_DATE, Direction.ASC)) == (
        "introducedDate asc"
    )


# ── Enumerations ────────────────────────────────────────────────────────────

def test_every_bill_type_renders_lowercase_in_a_path(client, transport):
    """The API's own URLs spell the type lowercase."""
    for bill_type in BillType:
        transport.add(Route.json(
            "GET", f"{V3}/bill/119/{bill_type.value}", fx.BILL_PAGE_1,
        ))

        async def go(chosen=bill_type):
            return await client.bills.by_type(119, chosen)

        run(go())
        assert transport.last.path == f"{V3}/bill/119/{bill_type.value}"


def test_amendment_types_resolve(client, transport):
    async def go():
        return await client.amendments.by_type(119, AmendmentType.HAMDT)

    run(go())
    assert transport.last.path == f"{V3}/amendment/119/hamdt"


def test_congresses_page_decodes(client):
    async def go():
        return await client.congresses.list()

    page = run(go())
    assert isinstance(page, CongressPage)
    assert page.items[0].name == "119th Congress"


# ── Composition ──────────────────────────────────────────────────────────────

def test_one_api_is_reached_through_three_mounts(transport):
    """A fixed mount, a bound context and a full call agree on the path."""
    path = f"{V3}/bill/119/hr/1/actions"
    transport.add(Route.json("GET", path, {
        "actions": [], "pagination": {"count": 0},
    }))
    transport.add(Route.json("GET", f"{V3}/bill/119/hr", fx.BILL_PAGE_1))
    client = AsyncCongress(api_key="k", transport=transport)

    async def go():
        bound = client.bills.bind(congress=119, bill_type="hr", bill_number=1)
        await bound.item.actions.list()
        house = client.house_bills.bind(congress=119)
        await house.bind(bill_number=1).actions.list()
        await house.list()

    asyncio.run(go())
    assert transport.paths() == [path, path, f"{V3}/bill/119/hr"]


def test_a_fixed_mount_cannot_be_rebound(transport):
    client = AsyncCongress(api_key="k", transport=transport)
    with pytest.raises(DefinitionError):
        client.house_bills.bind(bill_type="s")


def test_house_bills_need_a_congress(client, transport):
    """The mount names none, so it cannot go stale."""
    with pytest.raises(RequestValidationError, match="congress"):
        run(client.house_bills.list())
    assert transport.calls == []
