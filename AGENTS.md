# Agent Operating Rules (CarScraperPro)

These rules are mandatory for any agent working in this repository.

## 1) Internet Usage: Minimize Always

- Treat internet/network as expensive and constrained.
- Prefer local-first work: read/edit local files before any external call.
- Avoid non-essential downloads, uploads, package installs, and API calls.
- Do not run repeated remote checks when one check is enough.
- Batch network actions and keep them minimal.

## 2) Git Safety

- Never use `git add -A`.
- Stage only explicit file paths.
- Keep commits small and scoped.
- Do not push unless explicitly requested.
- Do not create PRs or upload artifacts unless explicitly requested.

## 3) Deploy/Runtime Caution

- No dedicated isolated test environment is guaranteed.
- Make small, reversible changes.
- Preserve API contracts unless explicitly asked to change them.
- Prefer low-cost validation first (syntax/import checks, targeted smoke checks).

## 4) Do Not Surprise the User

- Before any potentially expensive network action, state intent and why it is needed.
- Before any risky action, provide a rollback command.
- If uncertain, choose the lower-internet and lower-risk path.

## 5) Current Project Constraints

- Low-internet mode is always on by default.
- Existing live behavior is preferred over broad refactors.
- Use incremental refactors only, one seam at a time.
