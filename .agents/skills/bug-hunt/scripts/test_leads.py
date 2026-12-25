"""Check wrapped legacy lead records."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from leads import bullets


def test_bullets() -> None:
    """Keep source coordinates, continuation lines and empty sections."""
    assert bullets([]) == {}
    assert bullets(["  detached", "# title"]) == {}
    sample = ["", "- first", "  second", "", "- third"]
    assert bullets(sample) == {2: "first second", 5: "third"}


if __name__ == "__main__":
    test_bullets()
    print("ok")
