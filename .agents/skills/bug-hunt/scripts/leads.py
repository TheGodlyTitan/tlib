"""Evidence-based crosswalk for Endpoint's legacy follow-ups."""

from __future__ import annotations

from pathlib import Path
import re

from helpers import allocate, git, read
from report import Report


# Reviewed against the claims in remaining.md and the matching report bodies.
# Multiple targets distinguish independent callers or partial resolutions.
LINKS = {
    1: "messages.segments-01", 2: "messages.options-01", 3: "adapters.generics-01",
    4: "binding.generics-01", 6: "engine.parts-01", 7: "clients.base-01",
    8: "messages.addresses-01", 9: "adapters.structure-01", 10: "cache.sqlite-01",
    11: "engine.requests-01", 12: "adapters.registry-01",
    13: "messages.origins-01 messages.origins-02",
    14: "adapters.structure-02", 15: "adapters.structure-03",
    16: "adapters.generics-01 binding.generics-03", 17: "adapters.fields-02",
    18: "adapters.generics-03", 19: "binding.generics-02", 21: "adapters.msgspec-02",
    22: "clients.base-02", 23: "components.base-01", 25: "adapters.generics-01",
    26: "binding.hints-01", 27: "binding.hints-01", 28: "binding.plan-01",
    29: "adapters.structure-01", 30: "binding.hints-02", 31: "testing.transport-01",
    32: "testing.sendable-01", 33: "testing.sent_headers-01",
    34: "adapters.msgspec-01 adapters.pydantic-01", 35: "adapters.structure-01",
    36: "auth.api_key-01", 37: "codecs.form_codec-01", 40: "retry.policy-01",
    42: "messages.text-01", 43: "messages.query-01 messages.options-03",
    44: "auth.renewable-01", 45: "operations.pages-02", 47: "operations.base-01",
    48: "operations.base-02", 50: "operations.pages-01", 51: "operations.pages-01",
    52: "operations.pages-03", 53: "messages.origins-01 messages.origins-02",
    54: "testing.sendable-02", 55: "transports.httpx_messages-03",
    56: "testing.sendable-01",
    57: "engine.hops-01", 58: "engine.hops-02", 59: "transports.httpx_messages-01",
    60: "transports.httpx_messages-02", 62: "params.base-01",
    63: "transports.httpx_messages-05",
    65: "errors.request-01", 66: "mounts.declared-01", 67: "engine.exchange-01",
    68: "messages.text-01", 69: "errors.configuration-01",
    70: "messages.options-02 messages.options-03",
    71: "clients.checks-01", 72: "engine.exchange-02", 73: "adapters.fields-01",
    74: "operations.arguments-01", 76: "twin-01", 77: "twin-05", 78: "engine.hops-05",
    79: "twin-01 twin-06", 81: "testing.manifest-01", 82: "twin-04",
    83: "operations.blocking-01", 84: "transports.httpx-01", 85: "transports.httpx-02",
    86: "transports.checks-01", 87: "pagination.walk-01", 89: "params.query-01",
    90: "adapters.msgspec-01",
    91: "adapters.msgspec-01 adapters.stdlib-01 messages.query-02",
    92: "adapters.msgspec-01 adapters.pydantic-01 adapters.stdlib-01",
}
ELSEWHERE = {
    "adapters.msgspec-E1": "adapters.pydantic-08",
    "engine.renewal-E1": "auth.renewable-01",
    "messages.media-E1": "messages.response-06",
    "messages.stream-E1": "messages.async_stream-05",
    "operations.pages-E1": "operations.base-06",
    "params.header-E1": "params.base-03",
    "testing.inventory-E1": "operations.base-07",
}
DISPOSITIONS = {
    5: "Expected Any for bare base per 002 adapters.generics Checked",
    38: "Absent in six attempts. Recheck enum alias collisions if merging changes",
    41: "Timeout changed in 9e46a38. Recheck slow-answer test under load",
    49: "Inconclusive per 002 transports.httpx Checked. Recheck under load",
    61: "Resolved by HUNT-001/operations.arguments-02",
    68: "Punycode linked. IDNA disproved per messages.lines Checked",
    75: "Coverage confirmed in 002 mounts.declared. Recheck after bind changes",
    88: "Aliased renamed in 9e46a38. Recheck for shadowed tests",
}
# Each tuple records a narrower claim with its own historical proof.
EXTRA = {
    5: ("An unparameterized generic base leaves a dictionary unconverted",
        "adapters/generics.py:39", "002/modules/adapters.generics.md", "**U-05**:"),
    16: ("A variadic type parameter default stays unresolved", "adapters/fields.py:174",
         "002/modules/adapters.generics.md", "Ran U-05, the"),
    20: ("Struct and string subclass fail together", "adapters/msgspec.py:26",
         "002/modules/adapters.msgspec.md", "Ran U-20"),
    21: ("Unhashable set member raises DefinitionError on old msgspec",
         "adapters/msgspec.py:26",
         "002/modules/adapters.msgspec.md", "Ran U-20"),
    24: ("Non-finite Any fields become null", "adapters/pydantic.py:28",
         "002/modules/adapters.pydantic.md", "true, documented and tested"),
    39: ("One-shot Collection parameters disappear", "messages/options.py:24",
         "001/remaining.md", "**U-39**"),
    43: ("Deep Pydantic enum input raises RecursionError",
         "adapters/pydantic.py:28",
         "001/remaining.md", "**U-43**"),
    46: ("A lone surrogate appears in an XML error", "codecs/xml_codec.py:30",
         "001/remaining.md", "**U-46**"),
    64: ("Registry fallback guard lacks a regression test", "adapters/registry.py:30",
         "002/modules/adapters.registry.md", "U-64: removed"),
    80: ("A deeply nested dotted Awaitable survives conversion", "twin.py:143",
         "002/modules/twin.md", "deeply nested " + chr(96) + "typing.Awaitable"),
    100: ("Misleading blank CSV header diagnostic", "codecs/csv_codec.py:55",
          "001/modules/codecs.csv_codec.md", "A blank line before the header"),
    101: ("A bodiless 303 redirect retains encoding and language", "engine/hops.py:140",
          "001/modules/engine.hops.md", "A 303 drops only"),
    102: ("Assigning the exported chunk size has no effect", "testing/chunks.py:17",
          "001/modules/testing.chunks.md", "assigning to it changes nothing"),
}


def bullets(lines: list[str]) -> dict[int, str]:
    """Join wrapped Markdown bullets with their original line numbers."""
    rows  = {}
    start = 0
    for i, line in enumerate(lines, 1):
        if line.startswith("- "):
            start = i
            rows[i] = line[2:]
        elif line.startswith("  ") and start:
            rows[start] += " " + line.strip()
        else:
            start = 0
    return rows


def reconcile(
    source:  Path, records: dict[str, Report], aliases: dict[str, str],
    mapping: list[tuple], review: list[str], passing: set[str],
) -> dict[str, list[str]]:
    """Attach historical proof, follow-up decisions and bounded rechecks."""
    results   = {"001": [], "002": []}
    follow    = bullets(read(source / "001/remaining.md"))
    by_number = {}
    for line, text in follow.items():
        if match := re.match(r"\*\*U-(\d+)", text):
            by_number.setdefault(int(match[1]), (line, text))
    by_number[56] = by_number[35]
    by_number[41] = by_number[88] = (6, "See 9e46a38 and remaining.md.")
    targets = {
        n: [aliases["HUNT-002/" + key] for key in keys.split()]
        for n, keys in LINKS.items()
    }
    targets[61] = [aliases["HUNT-001/operations.arguments-02"]]

    def add(key: str, path: str, line: int, text: str,
            ids: list[str], result: str) -> None:
        origin = f"local/endpoint/hunts/{path}:{line}"
        links  = ", ".join(f"[{i}](../reports/{i}.md)" for i in ids)
        states = ", ".join(records[i].fields["status"] for i in ids)
        mapping.append((key, origin, ", ".join(ids), states or "lead", result))
        url = f"../../../local/endpoint/hunts/{path}#L{line}"
        results[path[:3]].append(f"- [{key}]({url}) {text} {links} · {result}")
        if "Recheck" in result:
            review.append(f"{key} {origin} {result}")

    for number, (title, place, file, needle) in EXTRA.items():
        lines    = read(source / file)
        line     = next(i for i, text in enumerate(lines, 1) if needle in text)
        text     = by_number[number][1] if number < 100 else lines[line - 1]
        evidence = text if file.endswith("remaining.md") else lines[line - 1]
        proof    = f"local/endpoint/hunts/{file}:{line}\n\n{evidence}"
        alias    = f"HUNT-001/original-{number}"
        if number < 100:
            alias = f"HUNT-001/U-{number:02d}/residual"
        if number == 5:
            alias = "HUNT-001/U-05"
        kind = "test" if number == 64 else "bug"
        key  = allocate(records, kind)
        fields = dict(id=key, title=title, type=kind, severity="low",
                      status="unverified",
                      where="src/endpoint/" + place, symbol="", question="", answer="",
                      note="Check historical proof and scope.", duplicate_of="")
        files = ["src/endpoint/" + place.split(":")[0]]
        if number == 64:
            files = ["tests/test_adapters.py"]
        lists = dict(files=files, known_as=[alias], commits=[], after=[], depends=[])
        parts = dict(Problem=text, Evidence=proof, Cause="To verify. " + text,
                     Context=f"{alias}. Location is a navigation hint at import.",
                     Fix="Determine the change after checking the intended behavior.",
                     Test=f"Replay the recorded case and check the claim. {title}.",
                     Verified="")
        if number == 5:
            fields.update(status="rejected", note=DISPOSITIONS[5])
            parts.update(Verified=proof, Cause=DISPOSITIONS[5],
                         Fix="Supply the missing type argument at the call site.")
        if number == 102:
            fields["note"] = "Owner intent unknown. No recommendation recorded."
        records[key] = Report(fields, lists, parts)
        targets.setdefault(number, []).append(key)
        if fields["status"] == "unverified":
            review.append(f"{alias} {key} check proof, scope and intent")
        if number >= 100:
            add(alias, file, line, title, [key], "Historical proof to verify")

    path   = "001/original/modules/auth.none.md"
    lines  = read(source / path)
    alias  = "HUNT-001/auth.none-E1"
    key    = allocate(records, "contract")
    reason = lines[39].split(" -- ", 1)[1]
    fields = dict(id=key, title=lines[38].split(": ", 1)[1], type="contract",
                  severity="low", status="rejected",
                  where="src/endpoint/components/base.py:285", symbol="sends_auth",
                  question="", answer="", note=reason, duplicate_of="")
    lists = dict(files=["src/endpoint/components/base.py",
                        "src/endpoint/operations/base.py"], known_as=[alias],
                 commits=[], after=[], depends=[])
    parts = dict(Problem=lines[42], Evidence="\n".join(lines[11:23]),
                 Cause=reason, Context=f"{alias}. local/endpoint/hunts/{path}:39-44",
                 Fix="Use False to disable credentials. See HUNT-001/auth.none-01.",
                 Test=lines[43], Verified=lines[39])
    records[key] = Report(fields, lists, parts)
    aliases[alias] = key

    historic = {
        41: ("test_transports", "test_a_slow_answer_times_out_and_is_repeated",
             "RequestOptions(timeout=0.5)", "The slow-answer timeout was too short"),
        88: ("test_layers", "test_a_test_file_defines_each_name_once",
             "class SentByAlias:", "A second Aliased definition hid the first"),
    }
    repo = source.parents[2]
    for n, (module, name, change, title) in historic.items():
        test = f"tests.{module}.{name}"
        file = "test_transports" if n == 41 else "test_adapters"
        path = f"tests/{file}.py"
        data = read(repo / "endpoint" / path)
        line = next(i for i, row in enumerate(data, 1) if change in row)
        oid  = git("-C", str(repo), "rev-parse", "9e46a38^{commit}")
        git("-C", str(repo), "merge-base", "--is-ancestor", oid, "HEAD")
        alias  = f"HUNT-001/U-{n:02d}"
        key    = allocate(records, "test")
        status = "fixed" if test in passing else "unverified"
        fields = dict(id=key, title=title, type="test", severity="low",
                      status=status, where=f"{path}:{line}", symbol="",
                      question="", answer="", note="", duplicate_of="")
        applied = [oid] if status == "fixed" else []
        lists = dict(files=[path], commits=applied, known_as=[alias],
                     after=[], depends=[])
        proof   = git("-C", str(repo), "show", "-s", "--format=%B", oid)
        checked = ""
        if applied:
            checked = f"{test} passed on Python 3.12 and 3.14. Patch present."
        parts = dict(Problem=title, Evidence=proof, Cause=title,
                     Context=f"{alias} · remaining.md:6 · {oid}",
                     Fix=change, Test=test, Verified=checked)
        records[key] = Report(fields, lists, parts)
        targets[n] = [key]

    for n in range(1, 93):
        line, text = by_number[n]
        ids    = targets.get(n, [])
        result = DISPOSITIONS.get(n, "Linked by behavior and evidence" if ids else "")
        if n in (41, 88) and records[ids[0]].fields["status"] == "fixed":
            result = "Applied in 9e46a38 and regression checked"
        if not result:
            result = "Recheck the recorded example against the current checkout"
        add(f"HUNT-001/U-{n:02d}", "001/remaining.md", line, text, ids, result)
        for key in ids:
            ref = f"HUNT-001/U-{n:02d} · remaining.md:{line}"
            records[key].parts["Context"] += f"\n\n{ref} · {text}"

    for line, text in follow.items():
        if line == 79:
            ids = [aliases["HUNT-001/adapters.generics-03"],
                   aliases["HUNT-002/adapters.generics-02"]]
            add("HUNT-001/remaining-blocked", "001/remaining.md", line, text,
                ids, "Reverted. Successor covers only the narrower case")
        if 384 < line < 428:
            result = "Recheck using the condition recorded here. " + text
            ids    = []
            if line in (394, 398, 410):
                module = {394: "clients.base", 398: "adapters.structure",
                          410: "messages.async_stream"}[line]
                result = f"See HUNT-002 {module} Checked. Recheck if conditions change"
                if line == 398:
                    ids = [aliases["HUNT-001/adapters.structure-09"]]
            for needle, key in (
                ("U-45", "operations.pages-02"), ("U-48", "operations.base-02"),
                ("**twin**", "twin-02"), ("messages.method", "messages.method-01"),
                ("messages.segments", "messages.segments-01"),
                ("HTTP/2", "transports.httpx_messages-04"),
                ("test_no_header", "messages.response-02"),
                ("messages.response-02", "messages.response-01"),
                ("binding.hints", "binding.hints-04"),
            ):
                if needle in text:
                    ids.append(aliases["HUNT-002/" + key])
                    result = "See linked decision or verification limits"
            add(f"HUNT-001/follow-up-{line}", "001/remaining.md", line,
                text, ids, result)

    for name in ("elsewhere", "unproven"):
        path = f"001/original/{name}.md"
        for line, row in enumerate(read(source / path), 1):
            if name == "elsewhere" and re.match(r"^\| [\w.]+-E\d+", row):
                key, _, text, state, outcome = row[2:-2].split(" | ")
                old   = ELSEWHERE.get(key, outcome)
                links = re.findall(r"[\w.]+-\d{2}", old)
                ids   = [aliases["HUNT-001/" + k] for k in links
                           if "HUNT-001/" + k in aliases]
                if key == "auth.none-E1":
                    ids = [aliases["HUNT-001/" + key]]
                result = state + " · " + outcome
                if len(ids) != len(links) or (not ids and state != "rejected"):
                    result += " · Recheck resolution against original module proof"
                add("HUNT-001/" + key, path, line, text, ids, result)
            if name == "unproven" and row.startswith("| [") and 30 < line < 83:
                _, text, outcome = row[2:-2].split(" | ")
                match = re.search(r"U-(\d+)", outcome)
                ids   = targets.get(int(match[1]), []) if match else []
                if line in (75, 78):
                    ids = targets[100 if line == 75 else 101]
                if line == 81:
                    ids = targets[102]
                later = {51: "binding.hints-04", 53: "messages.method-01",
                         60: "messages.segments-01", 63: "transports.httpx_messages-04"}
                if line in later:
                    ids = [aliases["HUNT-002/" + later[line]]]
                    outcome += " · See later evidence in HUNT-002"
                scope = {
                    70: "adapters.parsing-01", 71: "adapters.parsing-01",
                    76: "codecs.form_codec-02", 77: "codecs.xml_codec-01",
                    79: "messages.text-01", 80: "messages.response-01",
                }
                if line in scope:
                    ids = [aliases["HUNT-001/" + scope[line]]]
                if not ids and not match:
                    outcome += " · Recheck with the stated input in supported use"
                add(f"HUNT-001/original-{line}", path, line, text, ids, outcome)

    for path in sorted((source / "002/modules").glob("*.md")):
        lines = read(path)
        for line, text in bullets(lines).items():
            if line <= lines.index("## Checked") + 1:
                continue
            if "Every problem looked" not in text:
                ids = []
                for n in re.findall(r"U-(\d+)", text):
                    ids.extend(targets.get(int(n), []))
                is_adapter = path.stem in ("adapters.msgspec", "adapters.pydantic")
                if is_adapter and len(ids) > 1:
                    ids = [aliases[f"HUNT-002/{path.stem}-01"]]
                if path.stem == "adapters.structure":
                    ids = [aliases["HUNT-001/adapters.structure-09"]]
                if path.stem == "binding.hints":
                    ids = [aliases["HUNT-002/binding.hints-04"]]
                if path.stem == "transports.httpx_messages":
                    ids = [aliases["HUNT-002/transports.httpx_messages-04"]]
                add(f"HUNT-002/checked-{path.stem}-{line}", f"002/modules/{path.name}",
                    line, text, list(dict.fromkeys(ids)),
                    "Historical check. Recheck if the documented limits change")
    return results
