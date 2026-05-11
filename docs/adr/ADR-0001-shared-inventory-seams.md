# ADR-0001: Consolidate Inventory Query and Matching Seams

## Status

Accepted

## Date

2026-05-11

## Context

Wizard, search analysis, and agent chat had duplicated inventory filtering and matching logic.
This increased drift risk and made behavior fixes expensive to apply consistently.

## Decision

Introduce shared repository-level seams and route high-traffic paths through them:

- `apps/cars/repositories/inventory_query.py`
- `apps/cars/repositories/name_matching.py`
- `apps/cars/repositories/model_resolution.py`

Keep endpoint contracts unchanged while consolidating internal logic.

## Consequences

- Positive:
  - Higher locality for filter/matching fixes.
  - Lower behavior drift between Wizard and Agent flows.
  - Smaller and clearer refactor slices.
- Negative:
  - Additional indirection for view code.
  - Short-term compatibility wrappers during transition.

## Follow-ups

- Migrate remaining duplicated paths incrementally.
- Remove legacy wrappers once stable across deploy cycles.
