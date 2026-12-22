# Better Skill Suite build record

All 14 packages are built from the designs in `docs/` and pass their structural and script checks. None has been tested in an agent session. The four active skills in `.claude/skills/` are unchanged, and nothing here is installed.

This record replaces the per-skill build records that the catalog linked. On 2026-12-19 neither those records nor the packages they described could be found in the repository, its worktrees, or nearby folders.

## What was checked

| Check | Outcome |
| --- | --- |
| Six script test suites, Python 3.14 and 3.12 on Windows | Pass. One symlink test skipped, because this account cannot create symlinks. Python 3.11, the stated minimum, was not available to run. |
| `check_package.py --suite` on all 14 packages | No errors or warnings |
| Existing `check_skill.py --strict` on all 14 packages | Pass |
| `ruff`, `check_style.py` and `lint_docs.py` on the suite's Python | No errors. Advisory line-width warnings remain. |
| Shared excerpts against `MAP.md` and the Verification design | Match |
| Git snapshot commands in a scratch repository | Correct staged and working-tree contents. The real index was unchanged. |
| JSON examples for Agents, Recovery, Memory and Planning | Accepted by their scripts |
| Routing, behavior, baseline and parity, on Claude or Codex | **Not run** |

From the suite directory, repeat the main checks with:

```bash
python tools/sync_excerpts.py --check
python skills/better-skills/scripts/check_package.py skills/better-git --suite
python skills/better-memory/scripts/test_memory.py
```

After changing a canonical section in `MAP.md` or the Verification design, run `python tools/sync_excerpts.py` to update the packaged copies. Compare package digests with `--digests`.

## Coverage of the current skills

| Current skill | Carried into the suite | Not carried |
| --- | --- | --- |
| `agent-orchestration` | Delegation reasons, tiers, brief and return fields, writer limit of three, isolation, one retry, acceptance reruns, ordered integration | The table of model names for each host |
| `agent-skills` | Rule placement, removal test, package checks, trigger isolation, baselines, trimming, retirement | `check_infra.py`, which checks this repository's cross-references, and the audit that looks for new skill candidates |
| `agent-retrospective` | Evidence limits, carried-forward findings, proposals, approval, priority by recurrence | The run at the end of every session, plus the collector, template and validator |
| `python-standards` | Portable guidance only | All project rules and checkers. The map keeps this skill as the project authority. |

## Before cutover

1. Evaluate routing and the known failures on both hosts, following [EVALUATION.md](EVALUATION.md). Its launcher and fixture files are missing too, so they must be recreated. The `codex` command is not on this machine's PATH.
2. Include the installed plugins in the routing tests. The `agent-skills` and `superpowers` plugins have planning, review, verification, Git and delegation skills with similar triggers.
3. Keep or move the scripts that CI and the Claude hooks call by path. `.github/workflows/ci.yml` uses scripts from `agent-skills`, `agent-retrospective` and `python-standards`. `.claude/settings.json` uses scripts from `agent-skills` and `python-standards`.
4. Choose a private path for `BETTER_MEMORY_DB`.
5. Get the owner's approval, then follow the [cutover policy](MAP.md#active-workspace-skills).

## Package digests

SHA-256 over each package's file names and contents, from `tools/sync_excerpts.py --digests`.

```text
c4a56f39ab7ce602b62d303c870efd283c12b6926e53d6762da1c7f4c5030ed9  better-agents
b0b6ce63af2d7afa1543c0d0192cae112e15b823082b331382c05673280557c0  better-alignment
be4d8f7d5339de18302753dfe0364ade689c9a1a2c1041fc19abf9b13023af94  better-git
e52274d89ad5cc0902fa00dba0b1a72cd57c085074deac861c5c0e73f329dc55  better-memory
1e9e190776e1dbdee6230af8956de4fa8a7dbcf51657bc31effcba41c7ae05e2  better-performance
c42bd8781202af5a7fbe46c824bd6bc55d03cb5c9f7f0a2f9da09b5084f67a87  better-planning
6755731e924d50dbe1994b110441529e7db97ecb60bf9d0eaa4c1a04b90836e3  better-python
905832057ef119cc93a03ce2ca1b276df9f7e59abbf6a47c1d23c9d81f577824  better-recovery
8a7951c7755dcfc663576e75a06d0cda0c6a78550155e7db88a2075332cd2802  better-refactoring
b917ca7f62cc9c986929956b2e842e918c24f6ff96b67b844730811d2ae6abee  better-retrospection
84d0acbe77368bd00d0de302fb75c7745744821309b77a42aac3f6ef9fcbd76f  better-reviewing
02ea5cb99143ce596c72fec51317d03a54e6ebc06a79abc55f1a12d2f72f9298  better-skills
77c15fb164c47b55925774a76b50ae5f3b047fd477e24edd566343ca9406bcb3  better-verification
a944e8f0c2361809811e1bca611dee38ab7bf8286e64bd4aa060d02b3a058edd  better-writing
```
