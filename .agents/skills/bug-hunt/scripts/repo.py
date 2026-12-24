"""What git knows about the code a hunt covers."""

import subprocess
from pathlib import Path


def git(*args: str) -> str:
    """Return the output of a git command."""
    result = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout.strip()


def is_on_branch(folder: Path, commit: str) -> bool:
    """Return whether HEAD in a folder contains a commit."""
    try:
        git("-C", str(folder), "merge-base", "--is-ancestor", commit, "HEAD")
    except ValueError:
        return False
    return True


def module_name(path: str, scope: str) -> str:
    """Return a file's module name inside the scope, such as `codecs.base`."""
    inside = path.removeprefix(f"{scope}/") if path != scope else Path(path).name
    return inside.removesuffix(".py").replace("/", ".")


def scope_modules(commit: str, scope: str) -> dict[str, str]:
    """Return every module of the scope at a commit, with its file."""
    listed = git("ls-tree", "-r", "--full-tree", "--name-only", commit, "--", scope)
    return {module_name(path, scope): path for path in listed.splitlines()}


def size_of(commit: str, paths: list[str]) -> int:
    """Return how many lines some files had at a commit."""
    return sum(len(git("show", f"{commit}:{path}").splitlines()) for path in paths)
