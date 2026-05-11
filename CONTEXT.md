# BoomDeal Context

## Domain

- Product: BoomDeal / CarScraperPro
- Market: Omani used-car inventory aggregation and discovery
- Primary data sources: Dubizzle, OpenSooq, SooqCars
- Core user flows:
  - Manual Wizard (`/api/v1/landing/wizard/...`)
  - Agent Chat (`/api/v1/agent-chat/message/`)

## Core Concepts

- Inventory: car listings currently known in database.
- Active listing: listing visible to users (`is_available=True` and not deleted).
- Removed listing: listing retained historically but hidden (`is_available=False`).
- Search Analysis: market snapshot + listing output for selected filters.
- Model Resolution: normalization and matching from noisy user text to stored model names.

## Non-Negotiable Behavior

- Agent chat should remain inventory-grounded.
- Missing city in agent flow defaults to Muscat behavior.
- Cars are hidden, not deleted, when deprecated/removed.
- Refactors should preserve API contracts unless explicitly requested.

## Delivery Constraints

- Operate in low-internet mode by default.
- No `git add -A`; stage explicit files only.
- Prefer small reversible changes with checkpoint tags.
