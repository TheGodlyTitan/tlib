---
name: better-performance
description: >
  Measures a performance problem, finds the bottleneck and tests a targeted
  change under comparable conditions. Use when asked to make something faster,
  cut memory, latency, request count or cost by a stated amount, profile slow
  code, find why it slows with larger input, or benchmark two versions. Not for
  unmeasured cleanup, or for only checking an existing result against supplied
  criteria.
metadata:
  version: "1.0.0"
---

# Better Performance

Profile before changing anything, and compare like with like. A speedup caused by
a warm cache or a smaller input is not an improvement.

## Workflow

### 1. Agree on the target (Agent and Owner)

Before optimizing, settle:

- the workload, and why it represents real use
- the metric, its unit and direction, and how runs are combined
- the threshold, if there is one
- the behavior that must not change
- the run count, warmup and discard rule

Propose defaults and ask only about what is material. Use a local stand-in where
it is representative. Paid, rate-limited or state-changing runs need authorization
and a budget.

A request to find out why something is slow ends with a diagnosis. Make no change
and claim no pass.

### 2. Measure the baseline (Agent and Code)

Keep a runnable baseline on an exact target. Use a separate build or worktree when
both versions must run alternately. Read `references/measurement.md` before
choosing a harness, setting run counts or comparing noisy results.

### 3. Profile, then change (Agent and Code)

Find where the cost is. State the expected gain from removing it, and stop if that
cannot reach the target. Make the smallest authorized change that addresses it.
Treat a larger restructuring as its own behavior-preserving job.

### 4. Compare (Agent and Code)

- Run comparable trials under the agreed rules.
- Check functional behavior on the same candidate, separately from speed.
- Report baseline and candidate targets, workload, conditions, sample count,
  variation, every exclusion with its reason, and limits.

### 5. Decide what stays (Agent and Owner)

| Result | Then |
|---|---|
| Meets the target, behavior intact | Return it with the evidence. |
| Partial gain | Keep it isolated, report it honestly and ask the owner. |
| No gain, or a functional regression | Keep the evidence. Undo only your own change, when safe and authorized. |
| Invalid or inconclusive trials | Say so. Do not report a number as a result. |

Always state what the workspace now contains and which decision is pending. Ask
before widening the scope to reach the target.

Use `references/shared-formats.md` when another agent will judge the result.

## Boundaries

- The owner sets the metric, the trade-offs and what is good enough.
- If suitable measurement is unavailable, stop at a diagnosis and mark the target
  unverified.
- Never trade away correctness to reach a number.
