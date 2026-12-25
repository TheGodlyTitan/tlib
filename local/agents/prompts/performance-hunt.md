---
project: endpoint
focus: performance
---
# Performance Hunt

Use the `bug-hunt` skill to conduct an exhaustive performance investigation of `<project>`.

A highly experienced performance engineer reviewed this codebase and believes there is an order-of-magnitude improvement in runtime performance hiding within its implementation. Assume the opportunity exists until a thorough investigation provides evidence otherwise.

I want you to challenge the architecture, question existing implementation decisions, and investigate performance opportunities that would ordinarily be overlooked in a conventional code review.

## Investigation

Sweep the entire project for performance optimization opportunities, including:

- Algorithmic complexity and inefficient data structures.
- Unnecessary computation, allocations, copying and object construction.
- Repeated validation, serialization, deserialization and type introspection.
- Redundant abstraction layers and function dispatch.
- Caching, precomputation and reuse opportunities.
- Expensive initialization and import-time operations.
- Inefficient asynchronous execution and concurrency.
- Hot paths amplified by repeated execution.
- Architectural decisions that impose unnecessary runtime costs.

Do not limit the investigation to obvious local optimizations. Trace complete execution paths and investigate how costs accumulate across components.

Research alternative implementations, relevant Python internals, established optimization techniques, and comparable libraries where appropriate.

## Verification

For every credible optimization:

1. Identify the underlying cause of the performance cost.
2. Establish a reproducible baseline benchmark.
3. Develop an experimental implementation of the optimization.
4. Benchmark the proposed implementation under equivalent conditions.
5. Verify that functionality and public contracts remain unchanged.
6. Quantify the improvement, trade-offs and implementation complexity.

Measure both isolated performance and end-to-end performance where applicable. Distinguish actual improvements from measurement noise.

## Reporting

Create performance issue reports using the `bug-hunt` skill's established methodology and reporting format.

Each report must include:

- Affected components and source locations.
- Root cause.
- Proposed optimization.
- Before and after implementation.
- Reproducible benchmark.
- Before and after measurements.
- Percentage improvement and speedup multiplier.
- Behavioural implications and trade-offs.
- Recommended implementation decision.

Prioritize issues by measured performance impact rather than theoretical benefit.

## Constraints

- Do not permanently modify the project.
- Do not sacrifice correctness, public API contracts or maintainability for insignificant performance gains.
- Do not fabricate results or force measurements to meet the target.
- Do not stop after discovering the first significant improvement.
- Investigate unconventional approaches, even if they require substantial architectural changes.

## Objective

Aim for a **10x runtime speedup**, and investigate whether **100x improvements** are possible in individual execution paths.

Treat these targets as challenges to the existing implementation, not guaranteed outcomes.

The investigation is complete when credible performance opportunities have been exhausted, experimentally verified and documented, not merely when a handful of optimizations have been identified.