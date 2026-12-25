"""Test report structure and the owner's illustrative fixtures."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import ASSETS
from report import FIELDS, load, parse
from views import closed_view, open_view


def fixtures(root: Path) -> None:
    """Check raw mock failures and the expected normalized groups."""
    normalized = []
    for path in sorted((root / "reports").glob("*.md")):
        try:
            load(path)
        except ValueError as error:
            assert path.name in str(error) and "field" in str(error)
            print(error)
        else:
            raise AssertionError(path)
        raw = path.read_text(encoding="utf-8")
        # Keep the example body, with synthetic metadata for this test only.
        template = (ASSETS / "report.md").read_text(encoding="utf-8")
        item     = parse(template.split("## Problem")[0]
                     + "## Problem" + raw.split("## Problem")[1])
        key = path.stem.replace("BUG-0003", "CONTRACT-0001")
        item.fields.update(id=key, title=raw.splitlines()[2][8:-1],
                           where="src/test.py:1",
                           type=key.split("-")[0].lower(), status="open")
        item.lists["files"] = ["src/test.py"]
        if key == "CONTRACT-0001":
            item.fields["status"] = "fixed"
            item.lists["commits"] = ["abcdef0"]
        if key == "BUG-0002":
            item.fields["status"] = "unverified"
            item.parts["Verified"] = ""
        item.check(key)
        assert parse(item.render()) == item
        normalized.append(item)
    output = open_view(normalized)
    for label, count in (("Open", 2), ("Unverified", 1)):
        group = output.split("## " + label)[1].split("## ")[0]
        assert group.count("](reports/") == count
    assert "| Total | 3 |" in output and "[TEST-0001]" in output
    assert closed_view(normalized).count("](reports/") == 1


def test_schema() -> None:
    """Check round trips, filename, type, commits and missing evidence."""
    item = parse((ASSETS / "report.md").read_text(encoding="utf-8"))
    assert set(item.fields) | set(item.lists) == set(FIELDS)
    item.fields.update(id="BUG-0001", title="a | b", where="src/example.py:1")
    item.lists["files"] = ["src/example.py"]
    item.parts = dict.fromkeys(item.parts, "Recorded")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "BUG-0001.md"
        good = item.render()
        path.write_text(good, encoding="utf-8")
        assert load(path) == item
        for old, new, message in (
            ("BUG-0001", "BUG-L0001", "id"),
            ("type: bug", "type: contract", "type"),
            ("status: unverified", "status: fixed", "commits"),
            ("## Evidence\n\nRecorded", "## Evidence", "Evidence"),
            ("src/example", "../example", "where"),
        ):
            path.write_text(good.replace(old, new), encoding="utf-8")
            try:
                load(path)
            except ValueError as error:
                assert message in str(error) and str(path) in str(error)
            else:
                raise AssertionError(message)


if __name__ == "__main__":
    test_schema()
    if sys.argv[1:]:
        fixtures(Path(sys.argv[1]))
    print("ok")
