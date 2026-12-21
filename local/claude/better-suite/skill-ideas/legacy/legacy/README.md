# Pre-refactor skill snapshot

**Date:** 2026-12-16
**Commit:** `5483dfe8a437047001336f517d84982e83fe1266`
(`5483dfe naming-visibility phase 7: settle what the root package exports`)

Unmodified copies of the four live skills, the `code-style` candidate, and
`pyproject.toml` as they stood immediately before the skill boundary refactor
described in `.agents/memory/reports/code-style-review.md` §6 C10.

These are **not live skills.** They sit outside `.agents/skills/`, no
`AGENTS.md` or `CLAUDE.md` references them, and nothing loads them. They exist
only so the refactor can be undone or diffed against.

## What each folder is

| Folder | Was |
|---|---|
| `naming-conventions/` | `.agents/skills/naming-conventions/` — visibility, the leading underscore, class-attribute case |
| `docstring-writing/` | `.agents/skills/docstring-writing/` — docstring coverage, sections, content, comment form |
| `import-organizing/` | `.agents/skills/import-organizing/` — the module header, groups, order, `__all__` |
| `skill-lifecycle/` | `.agents/skills/skill-lifecycle/` — finding, drafting, reviewing and testing skills |
| `code-style/` | `.local/skill-ideas/code-style/` — the candidate, before it was trimmed and renamed to `python-layout` |
| `pyproject.toml` | The repo root `pyproject.toml`, before `W505`, `max-doc-length` and the `ignore` block |

`__pycache__` directories were dropped; everything else is byte-for-byte.

## How to restore

One skill, from this snapshot:

```bash
rm -rf .agents/skills/naming-conventions
cp -r .local/skill-ideas/legacy/naming-conventions .agents/skills/naming-conventions
```

`pyproject.toml`:

```bash
cp .local/skill-ideas/legacy/pyproject.toml pyproject.toml
```

`pyproject.toml` is the one file git can restore on its own, because it is the
only one of these that was tracked at that commit:

```bash
git checkout 5483dfe8a437047001336f517d84982e83fe1266 -- pyproject.toml
```

**`.agents/` was ignored and untracked at `5483dfe`** (`.gitignore:37`), and
`.local/skill-ideas/code-style/` never was tracked at all. There is no
`git checkout` route back to the pre-refactor skills -- this snapshot, added
with `git add -f`, is the only copy of them. Copy the folders back as above.

To restore everything the refactor touched:

```bash
cp .local/skill-ideas/legacy/pyproject.toml pyproject.toml
for s in naming-conventions docstring-writing import-organizing skill-lifecycle; do
  rm -rf ".agents/skills/$s"
  cp -r ".local/skill-ideas/legacy/$s" ".agents/skills/$s"
done
rm -rf .agents/skills/python-layout
cp -r .local/skill-ideas/legacy/code-style .local/skill-ideas/code-style
```

The last two lines matter: `python-layout` is new and the `code-style`
candidate was deleted, so restoring the four old skills alone leaves the tree
in neither state.
