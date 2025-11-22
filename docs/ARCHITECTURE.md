# BoomDeal Architecture & Operations Guide

## Overview
BoomDeal (CarScraperPro) aggregates used car listings from Oman platforms (Dubizzle, OpenSooq) with AI-powered search. Two main flows:
1. **Manual Wizard Flow**: Step-by-step filter selection
2. **Agentic Flow**: Conversational AI (Google Gemini via ADK)

---

## Tech Stack
| Layer | Technology |
|-------|------------|
| Frontend | Angular 17, TailwindCSS |
| Backend | Django 4.2+, DRF |
| Database | PostgreSQL 15 |
| Task Queue | Celery + Redis |
| AI | Google Gemini (gemini-2.5-flash) |
| Infrastructure | Docker, Nginx, GitHub Actions |

---

## Project Structure
```
car-scraper-pro/
├── apps/
│   ├── api/           # REST endpoints + chat views
│   ├── cars/          # Car/Brand/Model data models
│   ├── scrapers/      # Platform scrapers
│   └── wizard/        # Manual search wizard
├── carscraperpro/     # Django settings + Celery config
├── client/            # Angular frontend
├── deployment/        # deploy.sh, docs
├── nginx/             # Nginx configs (default, default_test)
└── .github/workflows/ # CI/CD
```

---

## API Endpoints

### Manual Wizard (via `apps.wizard`)
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/landing/wizard/makes` | GET | List car makes with counts |
| `/api/v1/landing/wizard/body-types` | GET | Body types filtered by make |
| `/api/v1/landing/wizard/models` | GET | Models filtered by make+body_type |
| `/api/v1/landing/wizard/years` | GET | Years filtered by make+body_type+model |
| `/api/v1/landing/search-analysis` | POST | Execute search and return analysis |

### Agentic Chat (via `apps.api`)
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/agent-chat/message/` | POST | Multi-agent chat with ADK sessions |
| `/api/v1/agent-chat/health/` | GET | Agent health check |
| `/api/v1/chat/message/` | POST | Legacy single-agent chat |

### Other
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health/` | GET | Server health check |
| `/admin/` | GET | Django admin |
| `/api/v1/cars/` | GET | Car listing (paginated) |
| `/api/v1/brands/` | GET | Brand listing |

---

## Background Jobs (Celery Beat)

### Scrapers (every 3 hours)
- `run_dubizzle_scraper`: Scrapes dubizzle.com.om
- `run_opensooq_scraper`: Scrapes om.opensooq.com

**Logic**:
1. Fetch listing pages (up to 200 pages)
2. Extract car details (price, mileage, year, etc.)
3. Normalize data (brand names, body types)
4. Upsert into `Car` model

### Deprecator (daily)
- `cleanup_old_cars`: Marks cars as `is_available=False` if not seen for 30 days

**Logic**:
```python
# From apps/cars/tasks.py
cutoff_date = timezone.now() - timedelta(days=30)
old_cars = Car.objects.filter(
    last_seen_at__lt=cutoff_date,
    is_available=True,
    is_deleted=False
)
old_cars.update(is_available=False)
```

---

## Deployment

### Servers
| Environment | URL | SSH | Path |
|-------------|-----|-----|------|
| Test | http://test.boomdeal.net:8080 | `ssh -p 2222 root@54.38.212.94` | `/root/boomdeal-test` |
| Production | https://boomdeal.net | `ssh -p 2222 root@54.38.212.94` | `/root/boomdeal-prod` |

### Deploy Commands
```bash
# Test
./deployment/deploy.sh test test-env

# Production
./deployment/deploy.sh prod master
```

### CI/CD (GitHub Actions)
- Push to `master` or `test-env` triggers `.github/workflows/build-and-push.yml`
- Builds Docker image with correct Angular environment
- Pushes to `ghcr.io/mahdisepirashidi/car-scraper-pro:<branch>`

---

## Common Issues & Fixes

### 1. Disk Full (100%)
**Symptoms**: DB crashes, containers fail to start
**Solution**:
```bash
ssh -p 2222 root@54.38.212.94
docker image prune -af
truncate -s 0 /var/lib/docker/containers/*/*-json.log
rm -rf /var/log/journal/*
```

### 2. ALLOWED_HOSTS Error (400 Bad Request)
**Symptoms**: `/health/` returns 400
**Solution**: Update `.env` on server:
```bash
# Test
ALLOWED_HOSTS=localhost,127.0.0.1,test.boomdeal.net

# Prod
ALLOWED_HOSTS=localhost,127.0.0.1,boomdeal.net,www.boomdeal.net
```
Then recreate container:
```bash
docker stop <container> && docker rm <container>
docker-compose up -d web
```

### 3. Frontend Shows Old Version
**Cause**: Docker images not rebuilt
**Solution**: Push to branch, wait for CI/CD, then run deploy.sh

### 4. Slow Builds
**Cause**: `--no-cache` flag or large context
**Solution**:
- Ensure `.dockerignore` excludes `node_modules`, `.venv`, `logs`
- Use GitHub Actions cache (`cache-from: type=gha`)

---

## Monitoring

### Health Check
```bash
curl https://boomdeal.net/health/
curl http://test.boomdeal.net:8080/health/
```

### Container Status
```bash
ssh -p 2222 root@54.38.212.94 "docker ps --format 'table {{.Names}}\t{{.Status}}'"
```

### Logs
```bash
ssh -p 2222 root@54.38.212.94 "docker logs boomdeal --tail 50"
ssh -p 2222 root@54.38.212.94 "docker logs boomdeal-test --tail 50"
```

### Database Stats
```bash
# Total active cars
docker exec boomdeal-test_db_1 psql -U carspro carscraperpro -c "SELECT COUNT(*) FROM cars_car WHERE is_available=true;"

# Recent scraper jobs
docker exec boomdeal-test_db_1 psql -U carspro carscraperpro -c "SELECT platform_id, status, cars_found, created_at FROM scrapers_scrapingjob ORDER BY created_at DESC LIMIT 5;"
```

---

## Environment Variables

### Required
| Variable | Description | Example |
|----------|-------------|---------|
| `SECRET_KEY` | Django secret | (random string) |
| `DB_NAME` | Database name | `carscraperpro` |
| `DB_USER` | Database user | `carspro` |
| `DB_PASSWORD` | Database password | `5432` |
| `DB_HOST` | Database host | `db` (Docker) or `localhost` |
| `REDIS_URL` | Redis URL | `redis://redis:6379/0` |
| `ALLOWED_HOSTS` | Django allowed hosts | `localhost,boomdeal.net` |
| `GEMINI_API_KEY` | Google AI API key | `AIza...` |

### Angular Build
| Variable | Values | Description |
|----------|--------|-------------|
| `ANGULAR_ENV` | `local`, `test`, `production` | Selects environment.ts |
| `NGINX` | `default_local`, `default_test`, `default` | Nginx config |

---

## Architecture Decisions

### Why Multi-Agent Chat?
The agentic flow uses ADK (Agent Development Kit) patterns:
1. **Conversation Agent**: Understands intent, extracts fields
2. **Query Agent**: Executes database queries

This allows natural language search: "Show me a Toyota Camry under 5000 OMR"

### Why Separate Wizard?
The manual wizard provides:
- Guaranteed filter options (only shows available values)
- Progressive filtering (each step narrows choices)
- Works without AI dependency

### Why Celery for Scrapers?
- Long-running tasks (2-3 hours per full scrape)
- Scheduled execution (every 3 hours)
- Retry handling on failures
- Queue isolation (separate `scraping` queue)
