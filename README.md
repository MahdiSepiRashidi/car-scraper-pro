<div align="center">

# BoomDeal — Car Scraper Pro

**An AI-powered used-car aggregator that unifies listings from multiple marketplaces and turns natural-language search into live, inventory-grounded matches.**

[![Live](https://img.shields.io/badge/live-boomdeal.net-2ea44f?style=flat-square)](https://boomdeal.net)
[![Django](https://img.shields.io/badge/Django-4.2-092E20?style=flat-square&logo=django)](https://www.djangoproject.com/)
[![Angular](https://img.shields.io/badge/Angular-19-DD0031?style=flat-square&logo=angular)](https://angular.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-336791?style=flat-square&logo=postgresql)](https://www.postgresql.org/)
[![Celery](https://img.shields.io/badge/Celery-Redis-37814A?style=flat-square&logo=celery)](https://docs.celeryq.dev/)
[![License](https://img.shields.io/badge/license-Proprietary-blue?style=flat-square)](#license)

</div>

---

## Overview

BoomDeal aggregates used-car inventory from multiple Omani marketplaces into a single, normalized
catalog and exposes it through two first-class search experiences:

- **Manual Wizard** — a guided, step-by-step filter flow (make → body type → model → year).
- **Conversational Agent** — a chat interface where buyers ask for cars in plain language
  (e.g. _"Show me a Toyota Camry 2020 under 8,000 OMR"_) and the agent resolves intent against
  **live inventory**, not against hard-coded suggestions.

Every answer the agent gives is grounded in the database: counts, available models, and available
years are queried in real time, so the product never recommends cars that do not exist.

> The production site is live at **[boomdeal.net](https://boomdeal.net)**.

## Highlights

- **Inventory-grounded AI agent.** A single, deterministic LLM turn produces structured JSON
  (extracted filters + reply), then the backend validates intent and runs a real database search.
  Counts and suggestions are never hallucinated — they come from the catalog.
- **Fuzzy model resolution.** Noisy input such as `"BWM M4"`, `"rav 4"`, `"c class"`, or shorthand
  `"S"` / `"S400"` is normalized and resolved against real `Brand`/`CarModel` rows, with a
  similarity-scored fallback that proposes nearby models with live counts.
- **Graceful "no results" handling.** When an exact year or trim is missing, the agent proposes
  the closest available year or similar model families and continues the conversation instead of
  looping on empty results.
- **Multi-platform scraping pipeline.** Pluggable scrapers per source with retry/backoff, rate
  limiting, raw-data staging, and a normalization/processing stage that deduplicates records.
- **Automatic inventory hygiene.** Scheduled Celery tasks validate listing URLs and deprecate
  stale listings by hiding them (`is_available=False`) rather than deleting history.
- **Production-grade delivery.** Multi-stage Docker builds, Nginx, PostgreSQL + Redis, scheduled
  Celery workers, and GitHub Actions CI/CD with GHCR image publishing.

## Architecture at a glance

```mermaid
flowchart LR
    subgraph Sources["Marketplaces"]
        D[Dubizzle]
        O[OpenSooq]
        S[SooqCars]
    end

    subgraph Pipeline["Scraping & Processing (Celery)"]
        SC["Scrapers\n(per-platform)"] --> RAW[(RawCarData\nstaging)]
        RAW --> PROC["CarDataProcessor\nnormalize + dedupe"]
    end

    subgraph Core["Django + DRF"]
        PROC --> DB[(PostgreSQL\nCatalog)]
        DB --> REPO["Repository seams\ninventory_query\nname_matching\nmodel_resolution"]
        REPO --> WIZ["Manual Wizard API"]
        REPO --> AGENT["Agent Chat API"]
        AGENT <--> LLM["OpenRouter LLM\ngrounded JSON"]
        AGENT <--> REDIS[(Redis\nsession cache)]
    end

    subgraph Edge["Delivery"]
        WIZ --> NGINX["Nginx"]
        AGENT --> NGINX
        NGINX --> ANG["Angular 19\nSSR client"]
    end

    D --> SC
    O --> SC
    S --> SC
```

The full breakdown — endpoints, background tasks, deprecation logic, and CI/CD — lives in
**[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

## Tech stack

| Layer | Technology |
| ----- | ---------- |
| Frontend | Angular 19 (standalone + SSR), TailwindCSS, Angular Material |
| Backend | Django 4.2, Django REST Framework, `drf-spectacular` (OpenAPI) |
| Database | PostgreSQL 15 |
| Task queue | Celery 5 + Redis, `django-celery-beat` (DB scheduler) |
| AI | OpenRouter chat completions with a structured-JSON agent contract |
| Infra | Docker multi-stage builds, Nginx, GitHub Actions → GHCR |

## How the agent stays trustworthy

The conversational flow is deliberately split so the LLM never invents inventory:

1. **One structured LLM turn.** The model receives the user message plus prior conversation state
   and returns JSON: `user_role`, `ready_to_query`, extracted `fields`, and a natural `message`.
2. **Deterministic guards.** The backend enforces required fields, detects brand changes, handles
   resets and meta questions, and applies shorthand-model rules — independent of the model.
3. **Grounded search.** Extracted fields are normalized against real `Brand`/`CarModel` rows, then
   a database query returns counts, price ranges, and listings. If nothing matches, the agent asks
   the user to pick from **real** nearby models or years.

Design rationale is captured in the ADRs:

- [ADR-0001 — Consolidate inventory query & matching seams](docs/adr/ADR-0001-shared-inventory-seams.md)
- [ADR-0002 — Low-internet & safe-operations policy](docs/adr/ADR-0002-low-internet-safe-ops.md)
- [ADR-0003 — Inventory-grounded conversational agent](docs/adr/ADR-0003-inventory-grounded-agent.md)

## Screenshots

| Conversational search | Manual wizard |
| --------------------- | ------------- |
| _(add `docs/screenshots/chat.png`)_ | _(add `docs/screenshots/wizard.png`)_ |

> Drop real UI captures into `docs/screenshots/` and replace the placeholders above — good
> screenshots are the single biggest credibility boost for a portfolio repo.

## Project layout

```
car-scraper-pro/
├── apps/
│   ├── api/          # REST API, agent contract, chat + search views
│   ├── cars/         # Catalog models, processing, repositories, tasks
│   ├── scrapers/     # Per-platform scrapers, raw data, job tracking
│   ├── wizard/       # Guided filter flow
│   └── common/       # Shared models, validators, utilities
├── client/           # Angular 19 frontend (SSR)
├── deployment/       # Deployment scripts and local setup docs
├── docs/             # Architecture, operations, security, ADRs
├── carscraperpro/    # Django project settings
├── docker-compose.yaml
└── Dockerfile
```

## Local development

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    |    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Frontend (separate terminal):

```bash
cd client
npm install
npm start
```

See **[deployment/LOCAL_SETUP.md](deployment/LOCAL_SETUP.md)** for the full local setup, and
**[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** for environment variables and services.

## Testing

```bash
# Fast, CI-safe unit tests for the agent chat flow (mocked LLM + DB-free)
python manage.py test apps.api.tests
```

The test suite covers pending-alternative handling (year and model options), flexible
confirmations, model-list intent, and similarity scoring for shorthand families.

## Documentation

- **[Architecture & API](docs/ARCHITECTURE.md)** — system overview, endpoints, background tasks, CI/CD
- **[Local Setup](deployment/LOCAL_SETUP.md)** — get started locally
- **[Operations](docs/OPERATIONS.md)** — deploy, restart, and rollback procedures
- **[Security](docs/SECURITY.md)** — credential management
- **[Architecture Decision Records](docs/adr/)** — key design decisions and their trade-offs

## License

Proprietary. All rights reserved. See [LICENSE](LICENSE).

---

<div align="center">
<sub>Built for the Omani used-car market · Django · Angular · Celery · OpenRouter</sub>
</div>
