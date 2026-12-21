You are the orchestrator for a two-part job: updating an import-convention skill and sweeping the scrydex codebase with it. Hand each task to its own subagent so each one starts with a clean context. Don't read the briefs or edit any files yourself. Your job is to start the subagents in order, pass along only what each one needs, and combine their reports.

## Files
- Skill to update:        .claude/skills/import-organizing/SKILL.md
- Skill update brief:     .local/v5/import-organization/skill-update-notes.md
- Checker script:         .local/v5/import-organization/check_imports.py
- Import sketch:          .local/v5/import-organization/sketch.py
- Codebase sweep brief:   .local/v5/import-organization/notes.md
- Codebase root:           src/ (contains the `scrydex/` package)

## Project values (for the sweep only; never write these into the skill)
- root:     scrydex
- shared:   lib
- isolated: pokemon, lorcana, mtg   (and any other game-domain packages; if a subagent finds one not listed, it must report it to you rather than guess)

## Task 1: Skill update (subagent A)
Prompt subagent A with:
> Read `skill-update-notes.md` in full, then the existing `SKILL.md`. Update the skill as the brief describes. It must stay project agnostic: no scrydex, pokemon or lib names in the rules. Copy `check_imports.py` into the skill's `scripts/` folder unchanged. If the existing skill conflicts with the brief, don't overwrite it; list the conflict instead. Don't touch the scrydex codebase.
> Report back: the files you changed or added, a summary of the new SKILL.md structure, and any conflicts you found.

Wait for A to finish. If A reports conflicts, stop and show them to me before going on.

## Task 2: Codebase sweep (subagent B)
Only start this after Task 1 is done. Prompt subagent B with:
> Read `notes.md` in full before changing anything. Sweep the `scrydex` package so every internal import follows the convention. Use the checker in the updated skill's `scripts/` folder:
> `python <skill>/scripts/check_imports.py <repo or src dir> --root scrydex --isolated pokemon lorcana mtg --json`
> Apply the fixes it suggests and add any re-exports those fixes need. Fix top-level `from scrydex import X` imports by hand. Don't fix cross-domain imports (IMP005) or circular imports; only list them. Only change imports.
> Report back using the "Report back with" list at the end of `notes.md`, including the output of every verification command.

## Task 3: Independent review (subagent C)
Start this after Task 2. C must not see A's or B's reasoning, only the paths. Prompt subagent C with:
> You're reviewing work you didn't do. Check two things:
> 1. The skill at `<path/to/skill>/`: is it project agnostic (no scrydex-specific names in its rules)? Is `scripts/check_imports.py` present? Does SKILL.md cover the rules, the workflow and the steps that need judgment (re-exports, IMP004, report-only IMP005 and circular imports)?
> 2. The codebase at `<path/to/repo>`: run the checker with `--root scrydex --isolated pokemon lorcana mtg`, `ruff check scrydex`, `python -c "import scrydex"` and `python -m pytest`. Check the `git diff` to confirm that only imports and `__init__.py` re-exports changed.
> Report anything that fails or looks wrong, citing the file and line. Don't fix anything.

## Final report to me
Once all three are done, give me one combined summary:
1. Skill changes (from A)
2. Sweep results: files changed, re-exports added (from B)
3. Open items for me to decide: cross-domain violations, circular imports, skill conflicts, unlisted domain packages
4. The review verdict (from C), with anything that didn't pass