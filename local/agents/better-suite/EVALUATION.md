# Skill evaluation

## Setup

Run fresh sessions in a clean temporary workspace outside the source repository. Include the project's normal instructions, relevant settings, and existing skills. Keep suite files, suite references, and the scoring rubric out of the workspace and prompts.

Use the Verification [isolated launcher](evaluations/better-verification/run_final_baseline.py) and [fixture module](evaluations/better-verification/final_baseline_fixtures.py) as templates. Copy them into the new evaluation directory and point the launcher at the new fixture module, protocol, and run directory. Put prompts in `PROMPTS` and staged task inputs in `FILES`. The launcher needs Python, Git, and the signed-in host CLIs on PATH. The [first-round launcher](evaluations/better-verification/run_baseline.py) illustrates per-host logging from the source workspace.

From the repository root, select each host, task, and trial with `--run`. For example, this runs trial 1 of the Verification handoff on both hosts. Use an unused `--attempt` number to preserve existing logs.

```powershell
python -B .local/better-skill-suite/evaluations/better-verification/run_final_baseline.py --attempt 2 --run codex F1 1 --run claude F1 1
```

## Screen

Before launch, write two or three tasks, their expected outcomes and pass rules, and what counts as a substantive failure. Run each task once per host. If a task fails its pass rule, repeat it twice on that host with the same prompt and rubric. Mark infrastructure failures separately from task outcomes.

## Decide

Park the skill unless the same substantive failure occurs in at least two of three runs of a task on one host. If it repeats, propose the smallest instruction change and stop for approval. Consider building a skill only after testing the approved change and observing the same recurring failure.

## Record

Save the tasks, rules, traces, outcomes, and uncovered cases in `evaluations/<skill>/`. Record the decision in [CATALOG.md](CATALOG.md).
