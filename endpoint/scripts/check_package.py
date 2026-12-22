"""Builds Endpoint and checks each distribution as a user would install it.

Run it from anywhere with an interpreter that has the `dev` extra:

    python scripts/check_package.py

The wheel and the sdist are each installed into clean environments outside the
repository: with no extra, then with each one. In every environment
`user_check.py` imports the package and calls a server on this machine. The
first failure ends the run with its output.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from email import message_from_bytes
from pathlib import Path
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import venv
import zipfile


ROOT   = Path(__file__).parents[1]
EXTRAS = ("", "pydantic", "msgspec")

WHEEL_ONLY = re.compile(r"endpoint/|endpoint-[^/]+\.dist-info/")
"""The only two folders a wheel may hold."""

SDIST_ONLY = re.compile(
    r"(src/endpoint/.*|src/endpoint\.egg-info/.*|(src|src/endpoint)?"
    r"|README\.md|LICENSE|PKG-INFO|MANIFEST\.in|pyproject\.toml|setup\.cfg)",
)
"""All an sdist may hold, its own top folder removed."""

SECRET = re.compile(
    rb"BEGIN [A-Z ]*PRIVATE KEY|sk_(?:live|test)_[A-Za-z0-9]{16,}"
    rb"|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}",
)


def run(*command: object, cwd: Path | None = None) -> str:
    """Return a command's output, ending the run if it fails."""
    environment = {
        name: value for name, value in os.environ.items()
        if name not in ("PYTHONPATH", "PYTHONHOME")
    }
    done = subprocess.run(
        [str(part) for part in command],
        cwd=cwd, env=environment, capture_output=True, text=True,
    )
    if done.returncode:
        raise SystemExit(f"{command} failed:\n{done.stdout}{done.stderr}")
    return done.stdout


def require(passed: object, problem: str) -> None:
    """End the run with `problem` unless a check passed."""
    if not passed:
        raise SystemExit(problem)


def read_wheel(path: Path) -> dict[str, bytes]:
    """Return a wheel's files by name."""
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def read_sdist(path: Path) -> dict[str, bytes]:
    """Return an sdist's files by name, without its own top folder."""
    with tarfile.open(path) as archive:
        return {
            member.name.partition("/")[2]: opened.read()
            for member in archive.getmembers()
            if (opened := archive.extractfile(member)) is not None
        }


def check_contents(wheel: dict[str, bytes], sdist: dict[str, bytes]) -> None:
    """Require what each distribution must hold, and nothing else."""
    for names, allowed in ((wheel, WHEEL_ONLY), (sdist, SDIST_ONLY)):
        match  = allowed.match if names is wheel else allowed.fullmatch
        others = [name for name in names if not match(name)]
        require(not others, f"files that should not be packaged: {others}")
        leaked = [name for name, data in names.items() if SECRET.search(data)]
        require(not leaked, f"files that look like they hold a secret: {leaked}")

    source  = {
        path.relative_to(ROOT / "src").as_posix(): path.read_bytes()
        for path in (ROOT / "src/endpoint").rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    shipped = {
        name: data for name, data in wheel.items()
        if name.startswith("endpoint/")
    }
    require(shipped == source, "the wheel's modules are not the repository's")
    require("endpoint/py.typed" in wheel, "the wheel has no py.typed")
    require(
        any(name.endswith("licenses/LICENSE") for name in wheel)
        and "LICENSE" in sdist,
        "a distribution has no license",
    )

    [metadata] = [
        message_from_bytes(data) for name, data in wheel.items()
        if name.endswith("METADATA")
    ]
    wanted = metadata.get_all("Requires-Dist") or []
    needed = [each for each in wanted if "extra ==" not in each]
    require(
        len(needed) == 1 and needed[0].startswith("httpx2"),
        f"the only runtime dependency is httpx2, but the wheel has {needed}",
    )
    require(metadata["License-Expression"] == "MIT", "the license is not MIT")


def check_installed(distribution: Path, extra: str, home: Path) -> str:
    """Install one distribution with one extra, and use it."""
    name   = f"{distribution.suffix.strip('.')}-{extra or 'plain'}"
    folder = home / name
    venv.create(folder, with_pip=True)
    scripts = "Scripts" if os.name == "nt" else "bin"
    python  = folder / scripts / "python"
    target  = f"{distribution}[{extra}]" if extra else distribution
    run(python, "-m", "pip", "install", "--quiet", "--no-cache-dir", target)
    run(python, "-m", "pip", "check")

    script = home / "user_check.py"
    run(python, "-I", "-W", "error", script, extra, cwd=home)
    if name == "whl-plain":
        # Only an installed copy shows whether a user's checker sees types.
        run(
            sys.executable, "-m", "mypy", "--strict", "--python-executable",
            python, "--disable-error-code=empty-body", script, cwd=home,
        )
    return name


def main() -> None:
    """Build, inspect and install both distributions."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as made:
        home = Path(made)
        dist = home / "dist"
        run(sys.executable, "-m", "build", "--outdir", dist, ROOT)
        [wheel], [sdist] = dist.glob("*.whl"), dist.glob("*.tar.gz")
        run(sys.executable, "-m", "twine", "check", "--strict", wheel, sdist)
        check_contents(read_wheel(wheel), read_sdist(sdist))
        print("built, with valid metadata and contents")

        script = Path(__file__).with_name("user_check.py")
        (home / script.name).write_bytes(script.read_bytes())
        with ThreadPoolExecutor(3) as pool:
            jobs = [
                pool.submit(check_installed, each, extra, home)
                for each in (wheel, sdist) for extra in EXTRAS
            ]
            for job in jobs:
                print("installed and used:", job.result())


if __name__ == "__main__":
    main()
