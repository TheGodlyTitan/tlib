# Prepare

1. Confirm approval and records ownership. Record answers and accepted safe
   defaults in `proposal.md`. Pause for unresolved explicit decisions.
2. Before switching, inspect the current branch, all untracked files,
   staged and unstaged diffs, `git ls-files -- <records>`
   and ignore rules for each record. Check the target branch for tracked
   records too. Preserve unrelated work and isolate overlapping edits.
   Ask if ownership is unclear or before changing ignore rules.
3. Create or switch to the approved branch and confirm its exact name.
   Record its starting commit (merge base with the agreed target for an
   existing branch) and the resolved proposal's SHA-256 in `progress.md`
   using `assets/progress-template.md`. Resume existing progress instead
   of overwriting it.
4. Index approved phase IDs, dependencies and tiers in progress. Check that
   each assembled brief meets `references/roadmap.md`. Resolve ignored
   records, tools and evidence in each checkout. If linked, verify and
   record the evidence digest alongside the proposal digest.
5. Resolve directory scopes at the approved tree. Check ownership against
   the inventory, including exclusions, missing paths, overlaps and shared
   resources. Record the tree and exceptions in progress. Never expand
   scope silently when new files appear.
