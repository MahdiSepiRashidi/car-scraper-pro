# Agent Start Checklist

Use this at the beginning of every agent session for reliable, low-risk execution.

## 1) Load Constraints First

Read, in this order:

1. `~/.codex/AGENTS.md` (global rules)
2. `<repo>/AGENTS.md` (project rules)
3. `docs/OPERATIONS.md` (deploy/restart/rollback policy)
4. `CONTEXT.md` (domain language and invariants)
5. `docs/adr/` (accepted architecture decisions)

## 2) Confirm Active Guardrails

Before doing work, restate:

- Low-internet mode is on.
- Never use `git add -A`.
- Never run `docker compose down -v`.
- Prefer small reversible slices.

## 3) Choose Validation Level

- Code-only change: run `python -m compileall` + `manage.py check`.
- Behavior-risk change: run focused tests if available.
- Deploy-impact change: run post-deploy smoke checks from `docs/OPERATIONS.md`.

## 4) Pre-Risky-Action Rule

Before deploy/restart/rollback:

- Show intended command.
- Show rollback command.
- Confirm whether restart-only or rebuild is needed using `docs/OPERATIONS.md` matrix.

## 5) End-of-Session Handoff

Record:

- What changed
- What was validated
- What remains
- Suggested next command
