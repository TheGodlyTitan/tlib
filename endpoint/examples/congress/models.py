"""Holds the models the Congress.gov wrapper decodes into.

Every field name here is the one the live API sends, which is camelCase
throughout. Python names stay snake_case and carry an alias, so an SDK
reads `bill.update_date` while the wire keeps ``updateDate``.

The envelope shape is the API's own, and each one is modelled here:
a list response is ``{"<plural>": [...], "pagination": {...},
"request": {...}}`` and a detail response is ``{"<singular>": {...},
"request": {...}}``. Endpoint imposes no envelope, so naming the key is
this package's job. An operation on one record then returns what is inside.
"""
from __future__ import annotations
from typing import Annotated
from enum import StrEnum

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field


__all__ = (
    "CosponsorPagination",
    "CosponsorsResponse",
    "SponsoredItemPage",
    "AmendmentResponse",
    "SummariesResponse",
    "RelatedBillPage",
    "CongressResponse",
    "AmendmentPage",
    "TitlesResponse",
    "ActionsPage",
    "MemberResponse",
    "CommitteePage",
    "SubjectsPage",
    "AmendmentType",
    "WireBillType",
    "TextResponse",
    "lowercase",
    "BillResponse",
    "CongressPage",
    "MemberPage",
    "Pagination",
    "BillAction",
    "BillSummary",
    "SponsoredItem",
    "LatestAction",
    "BillVersion",
    "Cosponsor",
    "BillTitle",
    "BillType",
    "LawType",
    "Amendment",
    "Congress",
    "Session",
    "Subject",
    "Member",
    "Term",
    "Page",
    "Bill",
)


class ApiModel(BaseModel):
    """Base for every model here, reading camelCase from the wire.

    ``populate_by_name`` lets a caller construct one with either spelling,
    and ``extra="ignore"`` keeps a newly added API field from breaking a
    decode -- the API adds fields without versioning.
    """

    model_config = ConfigDict(
        populate_by_name = True,
        extra            = "ignore",
    )


# ── Enumerations ─────────────────────────────────────────────────────────────

class BillType(StrEnum):
    """The eight bill and resolution types the API accepts.

    The API matches these case-insensitively in a path and returns them
    uppercase in a body. Lowercase is used here because that is the form
    the API's own URLs use.
    """

    HR      = "hr"
    S       = "s"
    HJRES   = "hjres"
    SJRES   = "sjres"
    HCONRES = "hconres"
    SCONRES = "sconres"
    HRES    = "hres"
    SRES    = "sres"


def lowercase(value: object) -> object:
    """Return `value` lowercased if it is text, unchanged otherwise.

    The API spells a type uppercase in a body and lowercase in a path.
    Anything that is not a string is passed through so Pydantic reports
    the real type error rather than one about `str.lower`.
    """
    return value.lower() if isinstance(value, str) else value


type WireBillType = Annotated[BillType, BeforeValidator(lowercase)]
"""A bill type as a body spells it, uppercase, coerced to `BillType`."""


class LawType(StrEnum):
    """The two law types, as the ``/law`` path spells them."""

    PUBLIC  = "pub"
    PRIVATE = "priv"


class AmendmentType(StrEnum):
    """The amendment types.

    ``SUAMDT`` exists only for the 97th and 98th Congresses.
    """

    HAMDT  = "hamdt"
    SAMDT  = "samdt"
    SUAMDT = "suamdt"


# ── Envelopes ────────────────────────────────────────────────────────────────

class Pagination(ApiModel):
    """The paging block a list response carries.

    Attributes
    ----------
    count : `int`
        Items in the whole collection, not on this page.
    next : `str` | `None`
        A complete URL for the following page, query string included.
        `None` on the last page. Pass it to `AsyncCongress.follow` rather than
        rebuilding it: the API's own link carries every filter the
        original call used.
    prev : `str` | `None`
        A complete URL for the preceding page. `None` when the offset is
        at the start of the collection.
    """

    count: int = 0
    next:  str | None = None
    prev:  str | None = None


class RequestEcho(ApiModel):
    """The API's echo of what it understood the request to be.

    Attributes
    ----------
    content_type : `str` | `None`
        The media type served, which is how a caller confirms a
        ``format=json`` default actually took effect.
    """

    content_type: str | None = Field(default=None, alias="contentType")
    format:       str | None = None


class Envelope(ApiModel):
    """Base for every response, carrying the echo every one of them has."""

    request: RequestEcho | None = None


class Page[ItemT](Envelope):
    """Base for a list response, carrying its paging block.

    The item list itself is not here: each endpoint names it differently
    -- ``bills``, ``members``, ``congresses`` -- so a concrete subclass
    declares the wire key and `items` exposes it under one name.
    """

    pagination: Pagination = Field(default_factory=Pagination)

    @property
    def items(self) -> list[ItemT]:
        """Return this page's items, whatever the API named the key.

        Raises
        ------
        `NotImplementedError`
            If a concrete page does not name its key, which would
            otherwise read as an empty collection.
        """
        raise NotImplementedError(f"{type(self).__name__} names no items")

    @property
    def has_more(self) -> bool:
        """Return whether a following page exists."""
        return self.pagination.next is not None

    def __len__(self) -> int:
        return len(self.items)


# ── Shared Fragments ─────────────────────────────────────────────────────────

class LatestAction(ApiModel):
    """The most recent action recorded against a bill or amendment.

    Attributes
    ----------
    action_date : `str` | `None`
        An ISO 8601 date, ``YYYY-MM-DD``.
    """

    action_date: str | None = Field(default=None, alias="actionDate")
    action_time: str | None = Field(default=None, alias="actionTime")
    text:        str | None = None


class PolicyArea(ApiModel):
    """The single policy area assigned to a bill."""

    name: str | None = None


class Sponsor(ApiModel):
    """One sponsoring member, as a bill embeds them."""

    bioguide_id:   str | None = Field(default=None, alias="bioguideId")
    full_name:     str | None = Field(default=None, alias="fullName")
    first_name:    str | None = Field(default=None, alias="firstName")
    last_name:     str | None = Field(default=None, alias="lastName")
    party:         str | None = None
    state:         str | None = None
    district:      int | None = None
    is_by_request: str | None = Field(default=None, alias="isByRequest")


# ── Bills ────────────────────────────────────────────────────────────────────

class Bill(ApiModel):
    """One bill or resolution.

    A list response carries a subset of these; a detail response carries
    the rest. Everything past the identity four is therefore optional, so
    one model serves both rather than splitting into summary and detail
    twins.

    Attributes
    ----------
    type : `WireBillType` | `None`
        The API returns this uppercase in a body and accepts it
        lowercase in a path, so the alias lowercases on the way in.
    number : `str` | `None`
        A string, not an integer: the API sends it quoted.
    """

    congress:      int | None = None
    type:          WireBillType | None = None
    number:        str | None = None
    title:         str | None = None
    origin_chamber: str | None = Field(default=None, alias="originChamber")
    origin_chamber_code: str | None = Field(
        default = None,
        alias   = "originChamberCode",
    )
    introduced_date: str | None = Field(default=None, alias="introducedDate")
    update_date:     str | None = Field(default=None, alias="updateDate")
    update_date_including_text: str | None = Field(
        default = None,
        alias   = "updateDateIncludingText",
    )
    latest_action: LatestAction | None = Field(
        default = None,
        alias   = "latestAction",
    )
    policy_area: PolicyArea | None = Field(default=None, alias="policyArea")
    sponsors:    list[Sponsor] = Field(default_factory=list)
    url:         str | None = None

    @property
    def citation(self) -> str | None:
        """Return the bill's conventional citation, such as ``HR 3076``.

        `None` where either the type or the number is absent, which a
        partial list item may be.
        """
        if self.type is None or self.number is None:
            return None
        return f"{self.type.upper()} {self.number}"


class BillPage(Page[Bill]):
    """A page of bills, keyed ``bills`` on the wire."""

    bills: list[Bill] = Field(default_factory=list)

    @property
    def items(self) -> list[Bill]:
        """Return this page's bills."""
        return self.bills


class BillResponse(Envelope):
    """A single bill, keyed ``bill`` on the wire."""

    bill: Bill


# ── Bill Sub-Resources ───────────────────────────────────────────────────────

class BillAction(ApiModel):
    """One action taken on a bill."""

    action_date: str | None = Field(default=None, alias="actionDate")
    action_code: str | None = Field(default=None, alias="actionCode")
    text:        str | None = None
    type:        str | None = None


class ActionsPage(Page[BillAction]):
    """A page of actions, keyed ``actions`` on the wire."""

    actions: list[BillAction] = Field(default_factory=list)

    @property
    def items(self) -> list[BillAction]:
        """Return this page's actions."""
        return self.actions


class Cosponsor(ApiModel):
    """One cosponsoring member."""

    bioguide_id:      str | None = Field(default=None, alias="bioguideId")
    full_name:        str | None = Field(default=None, alias="fullName")
    party:            str | None = None
    state:            str | None = None
    sponsorship_date: str | None = Field(
        default = None,
        alias   = "sponsorshipDate",
    )
    is_original_cosponsor: bool | None = Field(
        default = None,
        alias   = "isOriginalCosponsor",
    )


class CosponsorPagination(Pagination):
    """The paging block of a cosponsor listing, with its extra count.

    Attributes
    ----------
    count_including_withdrawn : `int` | `None`
        Cosponsors including those who withdrew. `None` where the API
        did not report it.
    """

    count_including_withdrawn: int | None = Field(
        default = None,
        alias   = "countIncludingWithdrawnCosponsors",
    )


class CosponsorsResponse(Page[Cosponsor]):
    """A page of cosponsors, keyed ``cosponsors`` on the wire."""

    pagination: CosponsorPagination = Field(  # pyright: ignore[reportIncompatibleVariableOverride]
        default_factory = CosponsorPagination,
    )
    cosponsors: list[Cosponsor] = Field(default_factory=list)

    @property
    def items(self) -> list[Cosponsor]:
        """Return this page's cosponsors."""
        return self.cosponsors


class BillSummary(ApiModel):
    """One written summary of a bill at one stage."""

    action_date:  str | None = Field(default=None, alias="actionDate")
    action_desc:  str | None = Field(default=None, alias="actionDesc")
    update_date:  str | None = Field(default=None, alias="updateDate")
    version_code: str | None = Field(default=None, alias="versionCode")
    text:         str | None = None


class SummariesResponse(Page[BillSummary]):
    """A page of summaries, keyed ``summaries`` on the wire."""

    summaries: list[BillSummary] = Field(default_factory=list)

    @property
    def items(self) -> list[BillSummary]:
        """Return this page's summaries."""
        return self.summaries


class BillTitle(ApiModel):
    """One of a bill's titles."""

    title:            str | None = None
    title_type:       str | None = Field(default=None, alias="titleType")
    title_type_code:  int | None = Field(default=None, alias="titleTypeCode")
    chamber_code:     str | None = Field(default=None, alias="chamberCode")


class TitlesResponse(Page[BillTitle]):
    """A page of titles, keyed ``titles`` on the wire."""

    titles: list[BillTitle] = Field(default_factory=list)

    @property
    def items(self) -> list[BillTitle]:
        """Return this page's titles."""
        return self.titles


class TextFormat(ApiModel):
    """One downloadable rendering of a bill's text."""

    type: str | None = None
    url:  str | None = None


class BillVersion(ApiModel):
    """One published version of a bill's text."""

    type:    str | None = None
    date:    str | None = None
    formats: list[TextFormat] = Field(default_factory=list)


class TextResponse(Page[BillVersion]):
    """A page of text versions.

    Keyed ``textVersions`` on the wire, not ``text``: the path segment
    and the response key disagree, which is why the key is declared here
    rather than inferred from the route.
    """

    text_versions: list[BillVersion] = Field(
        default_factory = list,
        alias           = "textVersions",
    )

    @property
    def items(self) -> list[BillVersion]:
        """Return this page's text versions."""
        return self.text_versions


class Subject(ApiModel):
    """One legislative subject term."""

    name:        str | None = None
    update_date: str | None = Field(default=None, alias="updateDate")


class SubjectsHolder(ApiModel):
    """The nested holder the subjects endpoint wraps its terms in."""

    legislative_subjects: list[Subject] = Field(
        default_factory = list,
        alias           = "legislativeSubjects",
    )
    policy_area: PolicyArea | None = Field(default=None, alias="policyArea")


class SubjectsPage(Page[Subject]):
    """A page of subjects.

    The only endpoint here that nests its collection two levels deep:
    ``subjects.legislativeSubjects`` rather than a flat list.
    """

    subjects: SubjectsHolder = Field(default_factory=SubjectsHolder)

    @property
    def items(self) -> list[Subject]:
        """Return this page's legislative subject terms."""
        return self.subjects.legislative_subjects


class RelatedBill(ApiModel):
    """One bill related to another, with the relationship named."""

    congress:      int | None = None
    type:          str | None = None
    number:        int | None = None
    title:         str | None = None
    url:           str | None = None
    latest_action: LatestAction | None = Field(
        default = None,
        alias   = "latestAction",
    )


class RelatedBillPage(Page[RelatedBill]):
    """A page of related bills, keyed ``relatedBills`` on the wire."""

    related_bills: list[RelatedBill] = Field(
        default_factory = list,
        alias           = "relatedBills",
    )

    @property
    def items(self) -> list[RelatedBill]:
        """Return this page's related bills."""
        return self.related_bills


class Committee(ApiModel):
    """One committee a bill was referred to."""

    name:        str | None = None
    chamber:     str | None = None
    type:        str | None = None
    system_code: str | None = Field(default=None, alias="systemCode")
    url:         str | None = None


class CommitteePage(Page[Committee]):
    """A page of committees, keyed ``committees`` on the wire."""

    committees: list[Committee] = Field(default_factory=list)

    @property
    def items(self) -> list[Committee]:
        """Return this page's committees."""
        return self.committees


# ── Amendments ───────────────────────────────────────────────────────────────

class Amendment(ApiModel):
    """One amendment to a bill, a treaty, or another amendment."""

    congress:       int | None = None
    type:           str | None = None
    number:         str | None = None
    purpose:        str | None = None
    description:    str | None = None
    proposed_date:  str | None = Field(default=None, alias="proposedDate")
    submitted_date: str | None = Field(default=None, alias="submittedDate")
    update_date:    str | None = Field(default=None, alias="updateDate")
    latest_action:  LatestAction | None = Field(
        default = None,
        alias   = "latestAction",
    )
    url: str | None = None


class AmendmentPage(Page[Amendment]):
    """A page of amendments, keyed ``amendments`` on the wire."""

    amendments: list[Amendment] = Field(default_factory=list)

    @property
    def items(self) -> list[Amendment]:
        """Return this page's amendments."""
        return self.amendments


class AmendmentResponse(Envelope):
    """A single amendment, keyed ``amendment`` on the wire."""

    amendment: Amendment


# ── Members ──────────────────────────────────────────────────────────────────

class Depiction(ApiModel):
    """A member's portrait and its attribution."""

    image_url:   str | None = Field(default=None, alias="imageUrl")
    attribution: str | None = None


class Term(ApiModel):
    """One term a member served."""

    chamber:     str | None = None
    congress:    int | None = None
    start_year:  int | None = Field(default=None, alias="startYear")
    end_year:    int | None = Field(default=None, alias="endYear")
    member_type: str | None = Field(default=None, alias="memberType")
    state_code:  str | None = Field(default=None, alias="stateCode")
    state_name:  str | None = Field(default=None, alias="stateName")
    district:    int | None = None


class TermHolder(ApiModel):
    """The holder a member list item wraps its terms in.

    A list item nests terms under an ``item`` key; a detail response
    returns them as a plain list. `Member.served_terms` reads both.
    """

    item: list[Term] = Field(default_factory=list)


class Member(ApiModel):
    """One member of Congress.

    Attributes
    ----------
    bioguide_id : `str` | `None`
        The Biographical Directory identifier, which is the path
        parameter every member sub-resource is addressed by.
    terms : `TermHolder` | `list[Term]` | `None`
        Shaped differently by the list and detail endpoints. Read
        `served_terms` instead of this field.
    """

    bioguide_id:   str | None = Field(default=None, alias="bioguideId")
    name:          str | None = None
    first_name:    str | None = Field(default=None, alias="firstName")
    last_name:     str | None = Field(default=None, alias="lastName")
    direct_order_name: str | None = Field(
        default = None,
        alias   = "directOrderName",
    )
    inverted_order_name: str | None = Field(
        default = None,
        alias   = "invertedOrderName",
    )
    party_name:    str | None = Field(default=None, alias="partyName")
    state:         str | None = None
    district:      int | None = None
    birth_year:    str | None = Field(default=None, alias="birthYear")
    death_year:    str | None = Field(default=None, alias="deathYear")
    current_member: bool | None = Field(default=None, alias="currentMember")
    official_url:  str | None = Field(default=None, alias="officialWebsiteUrl")
    update_date:   str | None = Field(default=None, alias="updateDate")
    depiction:     Depiction | None = None
    terms:         TermHolder | list[Term] | None = None
    url:           str | None = None

    @property
    def served_terms(self) -> list[Term]:
        """Return this member's terms, whichever shape the API sent.

        Returns an empty list where no terms were included, which a
        partial list item may be.
        """
        if isinstance(self.terms, TermHolder):
            return self.terms.item
        if isinstance(self.terms, list):
            return self.terms
        return []


class MemberPage(Page[Member]):
    """A page of members, keyed ``members`` on the wire."""

    members: list[Member] = Field(default_factory=list)

    @property
    def items(self) -> list[Member]:
        """Return this page's members."""
        return self.members


class MemberResponse(Envelope):
    """A single member, keyed ``member`` on the wire."""

    member: Member


class SponsoredItem(ApiModel):
    """One bill a member sponsored or cosponsored."""

    congress:        int | None = None
    type:            str | None = None
    number:          str | None = None
    title:           str | None = Field(default=None, alias="title")
    latest_title:    str | None = Field(default=None, alias="latestTitle")
    introduced_date: str | None = Field(default=None, alias="introducedDate")
    policy_area:     PolicyArea | None = Field(
        default = None,
        alias   = "policyArea",
    )
    latest_action: LatestAction | None = Field(
        default = None,
        alias   = "latestAction",
    )
    url: str | None = None


class SponsoredItemPage(Page[SponsoredItem]):
    """A page of sponsored or cosponsored legislation.

    Keyed ``sponsoredLegislation`` or ``cosponsoredLegislation``
    depending on the route, so both are declared and `items` returns
    whichever arrived.
    """

    sponsored_legislation: list[SponsoredItem] = Field(
        default_factory = list,
        alias           = "sponsoredLegislation",
    )
    cosponsored_legislation: list[SponsoredItem] = Field(
        default_factory = list,
        alias           = "cosponsoredLegislation",
    )

    @property
    def items(self) -> list[SponsoredItem]:
        """Return whichever of the two collections the route served."""
        return self.sponsored_legislation or self.cosponsored_legislation


# ── Congresses ───────────────────────────────────────────────────────────────

class Session(ApiModel):
    """One session of one chamber within a Congress.

    Attributes
    ----------
    number : `int` | `None`
        Absent for a special session, which the API does not number.
    type : `str` | `None`
        ``R`` for a regular session, ``S`` for a special one.
    """

    chamber:    str | None = None
    type:       str | None = None
    number:     int | None = None
    start_date: str | None = Field(default=None, alias="startDate")
    end_date:   str | None = Field(default=None, alias="endDate")


class Congress(ApiModel):
    """One Congress and the sessions it held."""

    name:       str | None = None
    number:     int | None = None
    start_year: str | None = Field(default=None, alias="startYear")
    end_year:   str | None = Field(default=None, alias="endYear")
    sessions:   list[Session] = Field(default_factory=list)
    update_date: str | None = Field(default=None, alias="updateDate")
    url:        str | None = None


class CongressPage(Page[Congress]):
    """A page of Congresses, keyed ``congresses`` on the wire.

    The API does not filter this collection at the list level.
    """

    congresses: list[Congress] = Field(default_factory=list)

    @property
    def items(self) -> list[Congress]:
        """Return this page's Congresses."""
        return self.congresses


class CongressResponse(Envelope):
    """A single Congress, keyed ``congress`` on the wire."""

    congress: Congress
