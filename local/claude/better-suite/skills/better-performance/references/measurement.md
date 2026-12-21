# Measurement

## Harness

Use the project's benchmark tool first, then the language's standard one. Measure
the operation the user waits for. A microbenchmark explains a cause but does not
establish an end-to-end gain.

Count discrete costs directly: requests, queries, allocations or bytes. A count
is exact, so one controlled run can settle it.

## Comparable conditions

Hold these equal, and record them: input, configuration, build mode, dependency
versions, machine, power mode, background load, concurrency and cache state.

- **Warm or cold:** choose the state that real use has. Reset or warm it the same
  way for both versions. Never compare a cold baseline with a warm candidate.
- **Order:** alternate versions as pairs, so drift affects both.
- **Profiler overhead:** profile to find the cause, then time without the profiler.

## Noise

1. Run baseline against baseline first. The spread is what your setup cannot
   distinguish.
2. Fix the run count and the discard rule before seeing candidate results.
3. Log every discarded run with the rule it broke. Never drop a run because it is
   inconvenient.
4. Report the spread beside the central value. The median resists outliers. Use a
   high percentile when the target concerns slow cases.
5. If the difference is within the baseline spread, the result is inconclusive.

## Improvement

For each comparable positive pair, in percent:

- lower is better: `100 * (baseline - candidate) / baseline`
- higher is better: `100 * (candidate - baseline) / baseline`

Combine pairs with the agreed method, such as the median. Reject pairs with a
missing, zero, negative or non-finite value, and report how many were rejected. Do
not average percentages from different workloads.

## Growth with input size

Measure at several sizes that span real use, and compare the ratio of cost to
size. One size cannot show how cost grows.
