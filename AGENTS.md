# Engineering Guidelines (BoomDeal / Car Scraper Pro)

These guidelines keep changes safe, reviewable, and consistent with the live product.

## 1) Reproducibility First

- Prefer local, deterministic checks (`python -m compileall`, `python manage.py check`) before
  relying on live services.
- Pin dependencies; avoid unnecessary dependency churn.
- Batch and minimize external API calls when validating behavior.

## 2) Git Safety

- Never use `git add -A`. Stage explicit file paths only.
- Keep commits small and scoped to one concern.
- Create a checkpoint tag before risky refactors, and provide a rollback command in the PR.
- Do not push or create PRs unless explicitly requested.

## 3) Deployment Caution

- Make small, reversible changes; deploy in slices.
- Preserve public API contracts unless a contract change is the explicit goal.
- Prefer service recreation over destructive teardown (`docker compose down -v` is banned).

## 4) Testing

- Add fast, DB-free unit tests (`SimpleTestCase`) for agent/chat logic where possible.
- Mock external LLM and network calls in tests.
- Run `python manage.py test apps.api.tests` before proposing changes to the agent flow.

## 5) Conventions

- Inventory filtering and name matching live in `apps/cars/repositories/` seams; route new code
  through them instead of re-implementing filter logic.
- Keep software behavior grounded in real inventory — never surface data the database doesn't hold.
