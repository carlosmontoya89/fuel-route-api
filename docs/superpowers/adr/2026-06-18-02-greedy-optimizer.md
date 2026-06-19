# ADR 2: Use a greedy fuel optimizer for the MVP

## Status
Accepted

## Context
Exact global optimization adds complexity that is unnecessary for the first release.

## Decision
Use a deterministic greedy optimizer that chooses the next reachable cheaper station when possible.

## Consequences
- The algorithm is fast and explainable.
- Results are stable and easy to test.
- It may not always be globally optimal, which is acceptable for the MVP.

