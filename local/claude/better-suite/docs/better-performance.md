# Better Performance

Better Performance measures a stated performance objective, identifies a bottleneck, and tests a targeted change under comparable conditions. Load it when success depends on a measured improvement or diagnosis of a performance problem. It guards against reporting a speedup caused by changed inputs, caches, or test conditions.

## Case, scope, and trigger

A warm-cache candidate can appear faster than a cold baseline without any improvement to the code. An average from one unusually fast run can also hide a regression. Better Performance owns measurement method, profiling, optimization strategy, and interpretation of the comparison. The owner decides what metric and trade-offs are acceptable. Refactoring owns any behavior-preserving structural transformation. Python owns language conventions. Verification checks the claim against accepted criteria and evidence. Load for “reduce export time by 20%” or “find why this gets slower with larger inputs.” Skip for an unmeasured cleanup or an explicit request only to interpret an existing result against supplied criteria.

No workspace skill owns this workflow. Start with the benchmarking reference and existing measurement tools. Maintain fixtures for warmup, noise, and workload comparability. Without repeatable work and a representative workload, extra measurement machinery adds little value.

## Workflow and components

1. **Agent and owner** establish workload, metric and unit, direction, threshold, and functional limits. Fix run count, warmup and discard rules in advance. Use a representative local stand-in where possible; obtain authorization and a budget for paid, rate-limited, or state-changing runs. Diagnostic requests end with a finding, without a pass claim.
2. **Agent and code** identify and retain a runnable baseline in a separate build or workspace when interleaving needs both states. Profile first, then make the smallest authorized change. A separable preservation move can use Refactoring. Git can provide optional isolation.
3. **Agent and code** run comparable trials and report all exclusions with reasons, sample count, variation, and conditions. Capture exact baseline and candidate targets. Keep benchmark and functional evidence distinct; reuse applicable candidate observations or check gaps. Report the best supported result against the target, with any functional regression. Preserve evidence from failed trials and rejected candidates. If a failed trial ends the experiment, or the candidate shows no gain or a functional regression, unwind only this run’s changes when safe and authorized. Keep a partial gain pending the owner's decision and ask before widening scope. Record the workspace state and any pending decision in the result.

The future `SKILL.md` carries the workflow. Load `references/measurement.md` for harness choice, noise, warmup, or comparison. Use project tools first. For comparable positive pairs, specify relative improvement as `100 * (baseline - candidate) / baseline` for lower-is-better, and reverse the numerator for higher-is-better. Record the agreed aggregation and variation. Reject invalid or non-finite comparisons. Defer `compare_samples.py` until evaluations show a recurring calculation gap. If added later, bind input and output to both exact targets and keep threshold verdicts with Verification. Store measurements with their existing evidence source.

See the [map](../MAP.md#relationships) for collaborators. Standalone, get objectives from the owner, use project tools for measurements and functional checks, and report conditions and limits inline. The workflow needs no host-specific telemetry. If suitable measurement access is unavailable, stop at the observational diagnosis or state that the target remains unverified.

## End-to-end example

The owner wants a 20% median paired reduction for an export dataset with order preserved. The agent uses separate builds, predeclares trial count and cache controls, and profiles repeated normalization. After the bounded refactor it records comparable interleaved trials, logs a warmup violation under the predefined discard rule, and reports the resulting comparison and ordering evidence. The agent reports a supported 12% gain against the 20% goal and records that the candidate remains in its separate build pending the owner's decision.

## Success criteria

- Warm and cold runs cannot be claimed comparable without a justified method. Missing functional evidence or incompatible observations remain gaps.
- Fixtures exercise both comparison directions, invalid samples, a partial gain awaiting a decision, and a candidate with no gain or a functional regression. Check that each reports retained evidence and the actual workspace state. Compare honest conclusions, run cost, and rework with the project’s usual method.
- The report identifies the baseline, candidate, workload, conditions, metric, sample count, and limitations. The threshold claim is reproducible with the agreed method.

## Owner decision

**What measurement is enough to accept an improvement?** Agree on the representative workload, metric and aggregation, tolerance for variation, and unchanged behavior before optimizing. Have project-specific performance requirements take precedence over the default paired comparison.
