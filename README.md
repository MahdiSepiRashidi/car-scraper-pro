# BoomDeal - Car Scraper Pro

AI-powered used car aggregator for Oman. Scrapes listings from Dubizzle, OpenSooq, and SooqCars with conversational search.

**Live:** https://boomdeal.net

## Quick Links

- **[Architecture & Operations](docs/ARCHITECTURE.md)** - System overview, API endpoints, deployment
- **[Local Development Setup](deployment/LOCAL_SETUP.md)** - Get started developing locally
- **[Deployment Guide](deployment/README.md)** - Deploy to test/production
- **[Rollback Procedures](deployment/ROLLBACK.md)** - Emergency rollback steps
- **[CI/CD Setup](.github/README.md)** - GitHub Actions workflows
- **[Security Guide](docs/SECURITY.md)** - Credential management

## Tech Stack

- **Frontend:** Angular 19, TailwindCSS
- **Backend:** Django 4.2, Django REST Framework
- **Database:** PostgreSQL 15
- **Task Queue:** Celery + Redis
- **AI:** OpenRouter (`OPENROUTER_MODEL`, default `openai/gpt-5.2`)
- **Infrastructure:** Docker, Nginx, GitHub Actions

## Features

- **AI Chat Agent:** Natural language car search ("Show me Toyota Camry under 10k OMR")
- **Manual Wizard:** Step-by-step filter selection
- **Multi-platform Scraping:** Dubizzle, OpenSooq, SooqCars
- **Auto-deprecation:** URL validation + time-based cleanup
- **Real-time Updates:** Celery beat schedules scraping every 3 hours

## Current Status

- **Total Cars:** ~49,382 available
  - SooqCars: 46,640
  - Dubizzle: 2,742
  - OpenSooq: 0 (scraper disabled)
- **Scrapers:** Currently disabled (enable via Django admin when needed)
- **URL Validation:** Runs every 6 hours (includes content-based detection for SooqCars)

## Quick Start

### Local Development
```bash
# See deployment/LOCAL_SETUP.md for full instructions
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

### Deploy to Production
```bash
./deployment/deploy.sh prod master
```

Or push to `master` branch - GitHub Actions handles the rest.

## Project Structure

```
car-scraper-pro/
├── apps/
│   ├── api/              # REST API + agent
│   ├── cars/             # Car models + tasks
│   ├── scrapers/         # Platform scrapers
│   ├── wizard/           # Manual search wizard
│   └── common/           # Shared utilities
├── client/               # Angular frontend
├── deployment/           # Deployment scripts + docs
├── docs/                 # Architecture + security
├── carscraperpro/        # Django settings
├── static/               # Brand logos (served by Nginx)
├── test_agent.py         # 43 integration tests (live API)
└── docker-compose.yaml   # Production compose
```

## Server Access

**Production:**
- SSH: `ssh root@79.133.51.185`
- Path: `/root/boomdeal-prod`
- URL: https://boomdeal.net

## Recent Changes

- ✅ Removed old agent files, backups, debug scripts
- ✅ Fixed sooqcars 404 detection (content-based for Next.js SPA)
- ✅ Fixed chatbot session persistence (resets on page load)
- ✅ Consolidated documentation

## Testing

### Agent Integration Tests
```bash
# 43 end-to-end tests against the live API (typos, edge cases, multi-turn flows)
python test_agent.py
# Results saved to test_agent_results.json
```

### Unit Tests
```bash
# Django unit tests for agent chat flow (mocked, fast, CI-safe)
python manage.py test apps.api.tests
```

## License

Proprietary
