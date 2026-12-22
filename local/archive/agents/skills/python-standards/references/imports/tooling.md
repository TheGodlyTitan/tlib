# Tooling

## Precedence

These rules are hand-maintained. A sorter the project runs in CI or on save
rewrites the header whether you agree or not, so where one is enforced, the
sorter wins on **ordering within a group** and these rules keep the rest:
group membership, the unit boundary, `TYPE_CHECKING` placement, deferred
imports, multi-name formatting, `__all__`.

Report it rather than fighting it. One line — "ruff sorts this header
alphabetically; left as the sorter produces it" — is the whole obligation.
Never add a per-file `noqa` or an exclusion to win an argument with a
configured tool.

Check for enforcement before starting: `pyproject.toml`, `ruff.toml`,
`.isort.cfg`, `setup.cfg`, `.pre-commit-config.yaml`, and the CI workflow. A
tool that is installed but wired into neither CI nor a hook is not enforced.

## What a sorter cannot do

No sorter produces dependency order or descending-length order; both encode
intent it cannot see. The isort `length_sort` and ruff `length-sort` options
sort *ascending*, which is not this rule. So:

- in a project with no enforced sorter, keep these rules by hand
- in a sorter-enforced project, let it sort and do not reformat on top

Either way, never hand-sort a header into a state the project's own tooling
undoes on the next commit.

## Making ruff agree where it can

Ruff's isort rules express part of this standard. The useful knobs:

```toml
[tool.ruff.lint]
extend-select = ["TID252"]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "parents"

[tool.ruff.lint.isort]
required-imports = ["from __future__ import annotations"]
force-sort-within-sections = false   # keeps bare `import x` after `from` imports
known-first-party = ["project"]
force-wrap-aliases = true
split-on-trailing-comma = true
```

`TID252` with `ban-relative-imports = "parents"` is the one part of the
sideways/down rule a linter can enforce on its own: it rejects every `..`
import. `known-first-party` is what separates group 3 from group 2 — without
it a sorter files your own package in with the third-party dependencies.

## Useful checks

- `ruff check --select I,TID252,F401,F403,F811,TC` — import order, the `..`
  ban, unused imports, wildcards, redefinitions, and the `TYPE_CHECKING`
  rules
- `python -c "import <module>"` — the module actually imports
- `python -X importtime -c "import <module>"` — evidence for the "measured
  import cost" bar on a deferred import

`F401` flags deliberate re-exports and side-effect imports too. Those are
false positives against `packages.md` and `edge-cases.md`; answer them with
`__all__` or an explanatory `noqa`, never by deleting the import.
