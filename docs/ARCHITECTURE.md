# BoomDeal Architecture & Operations Guide

## Overview
BoomDeal (CarScraperPro) aggregates used car listings from Oman platforms (Dubizzle, OpenSooq, SooqCars) with AI-powered search.

Two user flows:
1. **Manual Wizard**: Step-by-step filter selection (`/api/v1/landing/wizard/...`)
2. **Agent Chat**: Conversational AI search (`/api/v1/agent-chat/message/`)

## Tech Stack
| Layer | Technology |
|-------|------------|
| Frontend | Angular 19, TailwindCSS |
| Backend | Django 4.2+, DRF |
| Database | PostgreSQL 15 |
| Task Queue | Celery + Redis |
| AI Agent | OpenRouter (`OPENROUTER_MODEL`, default `openai/gpt-5.2`) |
| Infra | Docker, Nginx, GitHub Actions |

## Server
| | Details |
|---|---|
| IP | `79.133.51.185` |
| SSH | `ssh root@79.133.51.185` (port 22) |
| Prod URL | https://boomdeal.net |
| Prod path | `/root/boomdeal-prod` |
| Compose | `docker-compose.yaml` |

## Containers (Production)
| Name | Role |
|------|------|
| `boomdeal` | Django web + Nginx |
| `boomdeal-prod_db_1` | PostgreSQL 15 |
| `boomdeal-prod_redis_1` | Redis 7 |
| `boomdeal-worker` | Celery worker (queues: default, scraping, data_processing, maintenance) |
| `boomdeal-beat` | Celery beat (DatabaseScheduler) |

## Networking (Production)

- Publicly exposed: `web` on `80/443`.
- Internal only: PostgreSQL and Redis (do not publish `5432`/`6379` to the internet).

## API Endpoints

### Agent Chat
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/agent-chat/message/` | POST | Send message, get AI response + car results |
| `/api/v1/agent-chat/health/` | GET | Agent health check |
| `/api/v1/agent-chat/conversation/{id}/` | DELETE | Clear conversation |

Request: `{"message": "I want a Toyota Camry", "conversation_id": "optional-uuid"}`

Response: `{"message": "...", "conversation_id": "...", "has_results": bool, "analysis_data": {...}, "total_count": int, "ready_to_query": bool, "user_role": "buyer"|"seller"|null}`

### Manual Wizard
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/landing/wizard/makes` | GET | List car makes |
| `/api/v1/landing/wizard/body-types` | GET | Body types by make |
| `/api/v1/landing/wizard/models` | GET | Models by make+body_type |
| `/api/v1/landing/wizard/years` | GET | Years by make+body_type+model |
| `/api/v1/landing/search-analysis` | POST | Search + analysis |

### Other
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health/` | GET | Server health |
| `/admin/` | GET | Django admin |
| `/api/v1/cars/` | GET | Car listings (paginated) |
| `/api/v1/brands/` | GET | Brand listings |

## Background Tasks (Celery Beat)

### Active
| Task | Schedule | What it does |
|------|----------|--------------|
| `validate_car_urls_task` | Every 6 hours | Hits listing URLs, marks 404s as `is_available=False` |
| `cleanup_old_cars` | Daily | Marks cars not seen in 30 days as `is_available=False` |

### Scrapers (currently disabled — re-enable when needed)
| Task | Schedule | Platform |
|------|----------|----------|
| `run_dubizzle_scraper` | Every 3 hours | dubizzle.com.om |
| `run_opensooq_scraper` | Every 3 hours | om.opensooq.com |
| `run_sooqcars_scraper` | Every 3 hours | sooq-cars.com |

**Important**: Scrapers are disabled in the `django_celery_beat_periodictask` DB table. The beat config in `celery.py` defines them but `DatabaseScheduler` uses the DB as source of truth. Enable via Django admin.

## Deprecation Logic
Cars are hidden (not deleted) via two mechanisms:
1. **URL validation** (`validate_car_urls_task`): Checks actual listing URLs for 404s → sets `is_available=False`
2. **Time-based cleanup** (`cleanup_old_cars`): Cars not seen by scrapers for 30 days → `is_available=False`

Cars are NEVER deleted. `is_available=False` hides them from users.

## Deployment
```bash
# From local machine
./deployment/deploy.sh prod master

# Or via GitHub Actions — push to master triggers build + deploy
```

**NEVER use `docker-compose down -v`** — it deletes database volumes.

### Post-Deploy Checks (Agent)

Run after any deploy:

```bash
curl -fsS https://boomdeal.net/api/v1/agent-chat/health/
curl -fsS -X POST https://boomdeal.net/api/v1/agent-chat/message/ \
  -H 'Content-Type: application/json' \
  -d '{"message":"Toyota Camry 2020"}' | head -c 300
```

## CI/CD (GitHub Actions)
| Workflow | Trigger | What it does |
|----------|---------|--------------|
| `build-and-push.yml` | Push to master/test-env | Build Docker image, push to ghcr.io |
| `deploy-prod.yml` | After build (master) | SSH to server, pull image, restart containers |
| `deploy-test.yml` | After build (test-env) | Same for test server |
| `cleanup.yml` | Daily 2AM UTC | Check disk, prune Docker if >80% |

## Environment Variables
| Variable | Description |
|----------|-------------|
| `SECRET_KEY` | Django secret |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` | PostgreSQL |
| `REDIS_URL` | Redis connection |
| `ALLOWED_HOSTS` | Django allowed hosts |
| `OPENROUTER_API_KEY` | OpenRouter API key |
| `OPENROUTER_MODEL` | LLM model (currently `openai/gpt-5.2`) |
