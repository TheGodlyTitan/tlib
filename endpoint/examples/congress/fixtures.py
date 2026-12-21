"""Holds response fixtures shaped like the live API's own.

Hand-written from the service's published examples rather than captured,
so no API key appears in the tree and nothing here depends on the network.
Field names and nesting match the live responses; the data is trimmed.

``client.py`` names the traits these cover. The ones that matter are the
shapes a reader would not guess: ``textVersions`` under a ``/text`` path,
``subjects.legislativeSubjects`` nested twice, and a ``pagination.next``
that is a complete URL.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "COSPONSORS_PAGE",
    "SUBJECTS_PAGE",
    "CONGRESS_PAGE",
    "BILL_PAGE_1",
    "BILL_PAGE_2",
    "MEMBER_PAGE",
    "TEXT_PAGE",
    "REQUEST",
    "errors",
)


REQUEST: dict[str, Any] = {
    "contentType": "application/json",
    "format":      "json",
}
"""The echo the API appends to every response."""

HOST = "https://api.congress.gov"


# ── Bills ────────────────────────────────────────────────────────────────────

BILL_SUMMARY_ITEM: dict[str, Any] = {
    "congress":       119,
    "introducedDate": "2026-12-04",
    "latestAction":   {
        "actionDate": "2026-12-04",
        "text":       "Referred to the Committee on Transportation.",
    },
    "number":                  "11241",
    "originChamber":           "House",
    "originChamberCode":       "H",
    "title":                   "Water Cyber Shield Act of 2026",
    "type":                    "HR",
    "updateDate":              "2026-12-05",
    "updateDateIncludingText": "2026-12-05",
    "url": f"{HOST}/v3/bill/119/hr/11241?format=json",
}

BILL_PAGE_1: dict[str, Any] = {
    "bills":      [BILL_SUMMARY_ITEM],
    "pagination": {
        "count": 3,
        "next":  f"{HOST}/v3/bill?offset=1&limit=1&format=json",
    },
    "request": REQUEST,
}
"""First page of a two-page bill listing, with a full next-page URL."""

BILL_PAGE_2: dict[str, Any] = {
    "bills": [{
        **BILL_SUMMARY_ITEM,
        "number": "11242",
        "title":  "Grid Resilience Act of 2026",
    }],
    "pagination": {
        "count": 3,
        "prev":  f"{HOST}/v3/bill?offset=0&limit=1&format=json",
    },
    "request": REQUEST,
}
"""Last page: a prev link and no next, which ends a traversal."""

BILL_DETAIL: dict[str, Any] = {
    "bill": {
        "congress":          119,
        "type":              "HR",
        "number":            "1",
        "title":             "Lower Energy Costs Act",
        "originChamber":     "House",
        "originChamberCode": "H",
        "introducedDate":    "2026-01-09",
        "updateDate":        "2026-11-02",
        "latestAction": {
            "actionDate": "2026-03-30",
            "text":       "Received in the Senate.",
        },
        "policyArea": {"name": "Energy"},
        "sponsors":   [{
            "bioguideId": "S001176",
            "fullName":   "Rep. Scalise, Steve [R-LA-1]",
            "firstName":  "Steve",
            "lastName":   "Scalise",
            "party":      "R",
            "state":      "LA",
            "district":   1,
        }],
        "url": f"{HOST}/v3/bill/119/hr/1?format=json",
    },
    "request": REQUEST,
}

ACTIONS_PAGE: dict[str, Any] = {
    "actions": [
        {
            "actionDate": "2026-03-30",
            "actionCode": "H38310",
            "text":       "Received in the Senate.",
            "type":       "Floor",
        },
        {
            "actionDate": "2026-01-09",
            "actionCode": "Intro-H",
            "text":       "Introduced in House",
            "type":       "IntroReferral",
        },
    ],
    "pagination": {"count": 2},
    "request":    REQUEST,
}

COSPONSORS_PAGE: dict[str, Any] = {
    "cosponsors": [{
        "bioguideId":          "G000581",
        "fullName":            "Rep. Graves, Garret [R-LA-6]",
        "party":               "R",
        "state":               "LA",
        "sponsorshipDate":     "2026-01-09",
        "isOriginalCosponsor": True,
    }],
    "pagination": {
        "count": 1,
        "countIncludingWithdrawnCosponsors": 2,
    },
    "request": REQUEST,
}
"""Carries the extra withdrawn count only this endpoint reports."""

TEXT_PAGE: dict[str, Any] = {
    "textVersions": [{
        "type":    "Engrossed in House",
        "date":    "2026-03-30T04:00:00Z",
        "formats": [
            {"type": "Formatted Text", "url": f"{HOST}/text/hr1/eh.htm"},
            {"type": "PDF",            "url": f"{HOST}/text/hr1/eh.pdf"},
        ],
    }],
    "pagination": {"count": 1},
    "request":    REQUEST,
}
"""Keyed ``textVersions`` while its path segment is ``/text``."""

SUBJECTS_PAGE: dict[str, Any] = {
    "subjects": {
        "legislativeSubjects": [
            {"name": "Energy", "updateDate": "2026-02-01"},
            {"name": "Oil and gas", "updateDate": "2026-02-01"},
        ],
        "policyArea": {"name": "Energy"},
    },
    "pagination": {"count": 2},
    "request":    REQUEST,
}
"""Nests its collection two levels deep, unlike every sibling."""

TITLES_PAGE: dict[str, Any] = {
    "titles": [{
        "title":         "Lower Energy Costs Act",
        "titleType":     "Display Title",
        "titleTypeCode": 45,
        "chamberCode":   "H",
    }],
    "pagination": {"count": 1},
    "request":    REQUEST,
}

SUMMARIES_PAGE: dict[str, Any] = {
    "summaries": [{
        "actionDate":  "2026-01-09",
        "actionDesc":  "Introduced in House",
        "updateDate":  "2026-02-15T18:00:00Z",
        "versionCode": "00",
        "text":        "<p>Lower Energy Costs Act</p>",
    }],
    "pagination": {"count": 1},
    "request":    REQUEST,
}

COMMITTEES_PAGE: dict[str, Any] = {
    "committees": [{
        "name":       "Energy and Commerce Committee",
        "chamber":    "House",
        "type":       "Standing",
        "systemCode": "hsif00",
        "url":        f"{HOST}/v3/committee/house/hsif00?format=json",
    }],
    "pagination": {"count": 1},
    "request":    REQUEST,
}

RELATED_PAGE: dict[str, Any] = {
    "relatedBills": [{
        "congress": 119,
        "type":     "S",
        "number":   1234,
        "title":    "A related Senate measure",
        "url":      f"{HOST}/v3/bill/119/s/1234?format=json",
    }],
    "pagination": {"count": 1},
    "request":    REQUEST,
}

AMENDMENTS_PAGE: dict[str, Any] = {
    "amendments": [{
        "congress":      119,
        "type":          "HAMDT",
        "number":        "1",
        "purpose":       "An amendment to strike section 3.",
        "submittedDate": "2026-03-01",
        "updateDate":    "2026-03-02",
        "url":           f"{HOST}/v3/amendment/119/hamdt/1?format=json",
    }],
    "pagination": {"count": 1},
    "request":    REQUEST,
}

AMENDMENT_DETAIL: dict[str, Any] = {
    "amendment": {
        "congress":      119,
        "type":          "HAMDT",
        "number":        "1",
        "purpose":       "An amendment to strike section 3.",
        "submittedDate": "2026-03-01",
        "latestAction":  {
            "actionDate": "2026-03-02",
            "text":       "Agreed to by voice vote.",
        },
    },
    "request": REQUEST,
}


# ── Members ──────────────────────────────────────────────────────────────────

MEMBER_PAGE: dict[str, Any] = {
    "members": [{
        "bioguideId": "S001176",
        "name":       "Scalise, Steve",
        "partyName":  "Republican",
        "state":      "Louisiana",
        "district":   1,
        "url":        f"{HOST}/v3/member/S001176?format=json",
        "depiction":  {
            "imageUrl":    "https://www.congress.gov/img/member/s001176.jpg",
            "attribution": "Courtesy U.S. House of Representatives",
        },
        "terms": {"item": [{
            "chamber":   "House of Representatives",
            "startYear": 2008,
        }]},
    }],
    "pagination": {"count": 1},
    "request":    REQUEST,
}
"""A list item nesting its terms under ``terms.item``."""

MEMBER_DETAIL: dict[str, Any] = {
    "member": {
        "bioguideId":        "S001176",
        "directOrderName":   "Steve Scalise",
        "invertedOrderName": "Scalise, Steve",
        "firstName":         "Steve",
        "lastName":          "Scalise",
        "partyName":         "Republican",
        "state":             "Louisiana",
        "district":          1,
        "birthYear":         "1965",
        "currentMember":     True,
        "updateDate":        "2026-11-01T18:00:00Z",
        "terms": [{
            "chamber":    "House of Representatives",
            "congress":   119,
            "startYear":  2025,
            "endYear":    2027,
            "memberType": "Representative",
            "stateCode":  "LA",
            "stateName":  "Louisiana",
            "district":   1,
        }],
    },
    "request": REQUEST,
}
"""A detail response returning terms as a flat list, not nested."""

SPONSORED_PAGE: dict[str, Any] = {
    "sponsoredLegislation": [{
        "congress":       119,
        "type":           "HR",
        "number":         "1",
        "latestTitle":    "Lower Energy Costs Act",
        "introducedDate": "2026-01-09",
        "policyArea":     {"name": "Energy"},
    }],
    "pagination": {"count": 1},
    "request":    REQUEST,
}

COSPONSORED_PAGE: dict[str, Any] = {
    "cosponsoredLegislation": [{
        "congress":       119,
        "type":           "S",
        "number":         "50",
        "latestTitle":    "A Senate measure",
        "introducedDate": "2026-01-20",
    }],
    "pagination": {"count": 1},
    "request":    REQUEST,
}


# ── Congresses ───────────────────────────────────────────────────────────────

CONGRESS_PAGE: dict[str, Any] = {
    "congresses": [{
        "name":      "119th Congress",
        "startYear": "2025",
        "endYear":   "2027",
        "sessions":  [
            {
                "chamber":   "House of Representatives",
                "type":      "R",
                "number":    1,
                "startDate": "2025-01-03",
            },
        ],
        "url": f"{HOST}/v3/congress/119?format=json",
    }],
    "pagination": {"count": 1},
    "request":    REQUEST,
}

CONGRESS_DETAIL: dict[str, Any] = {
    "congress": {
        "name":       "119th Congress",
        "number":     119,
        "startYear":  "2025",
        "endYear":    "2027",
        "updateDate": "2025-01-03T18:37:12Z",
        "sessions":   [
            {
                "chamber":   "Senate",
                "type":      "R",
                "number":    1,
                "startDate": "2025-01-03",
                "endDate":   "2026-01-03",
            },
            {
                "chamber":   "Senate",
                "type":      "R",
                "number":    2,
                "startDate": "2026-01-03",
            },
        ],
    },
    "request": REQUEST,
}


# ── Errors ───────────────────────────────────────────────────────────────────

def errors(code: str, message: str) -> dict[str, Any]:
    """Return one api.data.gov error envelope.

    Parameters
    ----------
    code
        The gateway's code, such as ``API_KEY_INVALID``.
    """
    return {"error": {"code": code, "message": message}}


API_KEY_MISSING: dict[str, Any] = errors(
    "API_KEY_MISSING",
    "No api_key was supplied. Get one at https://api.data.gov",
)

API_KEY_INVALID: dict[str, Any] = errors(
    "API_KEY_INVALID",
    "An invalid api_key was supplied. Get one at https://api.data.gov",
)

OVER_RATE_LIMIT: dict[str, Any] = errors(
    "OVER_RATE_LIMIT",
    "You have exceeded your rate limit. Contact us at https://api.data.gov",
)
