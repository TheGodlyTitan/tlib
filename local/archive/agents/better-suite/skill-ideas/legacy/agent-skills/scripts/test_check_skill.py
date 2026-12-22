#!/usr/bin/env python3
"""Self-check: each check_skill rule fires on a breaking fixture and stays quiet otherwise."""
import tempfile
from pathlib import Path

from check_skill import check_skill

GOOD_BODY = """
# Demo

Run `python scripts/run.py`. See `references/guide.md` and `assets/boiler.md`.
"""


def build(tmp, name="demo", desc="Demo skill used by the self-check of check_skill.", body=GOOD_BODY,
          frontmatter=None, extras=(), scripts=(("run.py", "#!/usr/bin/env python3\n"), ("test_run.py", "#!/usr/bin/env python3\n"))):
    skill = Path(tmp) / name
    (skill / "scripts").mkdir(parents=True)
    (skill / "references").mkdir()
    (skill / "assets").mkdir()
    (skill / "references" / "guide.md").write_text("guide\n", encoding="utf-8")
    (skill / "assets" / "boiler.md").write_text("boiler\n", encoding="utf-8")
    for fname, content in scripts:
        (skill / "scripts" / fname).write_text(content, encoding="utf-8")
    fm = frontmatter if frontmatter is not None else f"---\nname: {name}\ndescription: {desc}\n---"
    (skill / "SKILL.md").write_text(f"{fm}\n{body}", encoding="utf-8")
    for rel, content in extras:
        path = skill / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return skill


def run(**kwargs):
    with tempfile.TemporaryDirectory() as tmp:
        return check_skill(build(tmp, **kwargs))


def hit(text, *needles):
    return any(all(n in line for n in needles) for line in text)


def demo():
    errors, warnings = run()
    assert not errors and not warnings, f"clean skill must pass: {errors} {warnings}"

    # Frontmatter rules
    assert hit(run(frontmatter="no frontmatter here")[0], "must start with")
    assert hit(run(frontmatter="---\ndescription: d\n---")[0], "'name'")
    assert hit(run(frontmatter="---\nname: demo\n---")[0], "'description'")
    assert hit(run(name="Demo_Bad")[0], "lowercase")
    assert hit(run(frontmatter="---\nname: other\ndescription: " + "d" * 30 + "\n---")[0], "must match parent")
    assert hit(run(desc="d" * 1025)[0], "1024")
    assert hit(run(desc="short")[1], "very short")
    assert hit(run(frontmatter="---\nname: demo\ndescription: d\nbogus: 1\n---")[1], "Non-standard frontmatter")

    # Body rules
    assert hit(run(body="\n")[0], "body is empty")
    assert hit(run(body=GOOD_BODY + "\n" * 520)[1], "recommended")
    assert hit(run(body="# Demo\n\nSee `scripts/missing.py`.\n")[0], "missing file")

    # Packaging rules
    assert hit(run(extras=[("NOTES.md", "x\n")])[1], "Unexpected top-level file")
    assert hit(run(extras=[("docs/x.md", "x\n")])[1], "Non-standard top-level directory")
    assert hit(run(extras=[("__pycache__/x.pyc", "x\n")])[1], "Build cache")
    assert hit(run(extras=[(".DS_Store", "x\n")])[1], "Junk file")

    # Bundled resources
    assert hit(run(body="# Demo\n\nRun `python scripts/run.py`.\n")[1], "Unreferenced resource", "guide.md")
    assert hit(run(scripts=[("run.py", "no shebang\n"), ("test_run.py", "#!/x\n")])[1], "shebang")
    assert hit(run(scripts=[("run.py", "#!/x\n")])[1], "no 'test_' self-check")

    # __pycache__ inside scripts/ must not produce resource or shebang warnings
    cached = run(extras=[("scripts/__pycache__/run.cpython-314.pyc", "x\n")])[1]
    assert not hit(cached, "run.cpython-314.pyc"), f"pycache leaked into warnings: {cached}"

    # Bad target
    assert hit(check_skill(Path("does-not-exist"))[0], "must be a skill directory")

    print("OK: all rules fire on breaking fixtures and stay quiet on valid ones.")


if __name__ == "__main__":
    demo()
