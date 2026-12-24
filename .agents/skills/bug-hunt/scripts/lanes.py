"""Split open findings into lanes that can be fixed at the same time."""

from checks import SEVERITIES
from finding import Finding

BATCH = 8  # Findings one fix agent handles.
DONE  = ("fixed", "stale", "rejected")


def rank(finding: Finding) -> tuple[int, str]:
    """Return the sort key: worst severity first, then ID."""
    severity = finding.fields.get("Severity", "")
    place    = SEVERITIES.index(severity) if severity in SEVERITIES else len(SEVERITIES)
    return place, finding.ident


def select(
    found: list[Finding],
    only:  set[str],
) -> tuple[dict[str, Finding], dict[str, str]]:
    """Return the findings ready to fix, and why each other open one is not."""
    ready:   dict[str, Finding] = {}
    skipped: dict[str, str]     = {}
    by_id = {finding.ident: finding for finding in found}
    for finding in found:
        if finding.status != "open":
            continue
        if finding.is_waiting:
            skipped[finding.ident] = "waiting for the owner's answer"
        elif only and not only & {finding.ident, finding.fields["Severity"]}:
            skipped[finding.ident] = "outside --only"
        else:
            ready[finding.ident] = finding
    # Dropping one finding can strand another, so repeat until nothing changes.
    changed = True
    while changed:
        changed = False
        for ident, finding in list(ready.items()):
            for other in finding.depends:
                if other not in ready and by_id[other].status not in DONE:
                    skipped[ident] = f"depends on {other}, which is not being fixed"
                    del ready[ident]
                    changed = True
                    break
    return ready, skipped


def group(ready: dict[str, Finding]) -> list[list[Finding]]:
    """Return findings joined by a shared file or a dependency."""
    parent = {ident: ident for ident in ready}

    def top(ident: str) -> str:
        while parent[ident] != ident:
            ident = parent[ident]
        return ident

    owner: dict[str, str] = {}
    for ident, finding in ready.items():
        for path in finding.files:
            parent[top(ident)] = top(owner.setdefault(path, ident))
        for other in finding.depends:
            if other in ready:
                parent[top(ident)] = top(other)
    groups: dict[str, list[Finding]] = {}
    for ident, finding in ready.items():
        groups.setdefault(top(ident), []).append(finding)
    return list(groups.values())


def order(members: list[Finding]) -> list[Finding]:
    """Return a group worst first, with each dependency before its user."""
    left   = sorted(members, key=rank)
    result: list[Finding] = []
    while left:
        waiting = {finding.ident for finding in left}
        free    = next((f for f in left if not waiting & set(f.depends)), None)
        if free is None:
            raise ValueError(f"circular Depends among {sorted(waiting)}")
        result.append(free)
        left.remove(free)
    return result


def make_lanes(ready: dict[str, Finding]) -> list[list[list[Finding]]]:
    """Return lanes of batches. Lanes share no file; batches in one do."""
    groups = [order(members) for members in group(ready)]
    groups.sort(key=lambda members: min(rank(finding) for finding in members))
    lanes: list[list[Finding]] = []
    for members in groups:
        room = next((x for x in lanes if len(x) + len(members) <= BATCH), None)
        if room is None:
            lanes.append(members)
        else:
            room += members
    return [
        [lane[i : i + BATCH] for i in range(0, len(lane), BATCH)] for lane in lanes
    ]
