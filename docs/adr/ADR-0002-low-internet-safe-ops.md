# ADR-0002: Low-Internet and Safe-Operations Policy

## Status

Accepted

## Date

2026-05-11

## Context

Project operations run under expensive/limited internet conditions and without a dedicated isolated test environment in some sessions.
Unscoped network-heavy workflows and broad git staging increase operational risk.

## Decision

Adopt mandatory operational constraints:

- Default to low-internet mode.
- Prefer local-first validation (`compileall`, `manage.py check`, narrow smoke checks).
- Stage explicit files only; never use `git add -A`.
- Use small reversible slices and checkpoint tags before risky operations.

## Consequences

- Positive:
  - Lower operational cost and fewer accidental heavy network actions.
  - Safer refactor cadence in constrained environments.
- Negative:
  - Slower broad test coverage feedback when full env is unavailable.
  - More discipline required for manual checkpoints and selective staging.
