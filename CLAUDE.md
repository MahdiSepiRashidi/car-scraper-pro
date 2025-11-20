# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

BoomDeal is a car listing aggregation and search platform built with Django (backend) and Angular (frontend). It features:
- Multi-source car scraping with Selenium/BeautifulSoup
- AI-powered multi-agent chat system using Google ADK (Agent Development Kit)
- Advanced search and filtering with PostgreSQL full-text search
- Celery-based asynchronous task processing
- Docker-based deployment with nginx + gunicorn

## Architecture

### Backend (Django)
```
apps/
├── api/          # REST API endpoints, multi-agent chat system
├── cars/         # Car and brand models, management commands
├── scrapers/     # Web scraping services for car listings
├── wizard/       # Search wizard and analysis views
└── common/       # Shared utilities

carscraperpro/
├── settings/     # Environment-specific settings (base, development, production)
├── celery.py     # Celery configuration for async tasks
└── urls.py       # Root URL configuration
```

### Frontend (Angular 19)
```
client/src/
├── app/
│   ├── components/  # UI components (search, analysis, chat)
│   ├── services/    # API services
│   └── models/      # TypeScript models
└── environments/    # Environment configs (local, test, production)
```

### Key Technologies
- **Backend**: Django 5.0, Django REST Framework, PostgreSQL, Redis, Celery, Selenium
- **Frontend**: Angular 19, Material UI, RxJS
- **AI/ML**: Google ADK for multi-agent systems, BM25 for fuzzy matching
- **Deployment**: Docker, nginx, gunicorn

## Common Development Commands

### Local Development

#### Backend (Django)
```bash
# Activate virtual environment
source .venv/bin/activate  # or use `uv`

# Run migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Run development server (Celery workers will also be needed)
python manage.py runserver

# Run Celery worker
celery -A carscraperpro worker -l debug -Q default,scraping,data_processing,maintenance

# Run Celery beat (scheduler)
celery -A carscraperpro beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler

# Management commands
python manage.py backfill_cities           # Backfill city data
python manage.py validate_car_urls         # Validate car listing URLs
```

#### Frontend (Angular)
```bash
cd client

# Install dependencies
npm install

# Run dev server with proxy (connects to Django backend)
npm start  # Uses proxy.conf.json

# Build for specific environment
npm run build -- --configuration=local
npm run build -- --configuration=test
npm run build -- --configuration=production

# Run tests
npm test
```

### Docker Operations

#### Local Development
```bash
# Build and start all services
docker-compose up --build

# Start without rebuild
docker-compose up

# Stop services
docker-compose down

# View logs
docker-compose logs -f web
```

#### Test Server Deployment
```bash
# SSH to server
ssh -p 2222 root@54.38.212.94

# Navigate to test directory
cd /root/boomdeal-test

# Pull latest code
git fetch origin
git checkout test-env
git pull origin test-env

# Rebuild and restart (CRITICAL: must rebuild after code changes!)
docker-compose -f docker-compose.test.yaml down
docker-compose -f docker-compose.test.yaml build --no-cache
docker-compose -f docker-compose.test.yaml up -d

# View logs
docker-compose -f docker-compose.test.yaml logs -f web

# Access Django shell in container
docker exec -it boomdeal-test python manage.py shell
```

#### Production Server Deployment
```bash
# SSH to server
ssh -p 2222 root@54.38.212.94

# Navigate to production directory
cd /root/boomdeal-prod

# Pull latest code from master
git pull origin master

# Rebuild and restart (CRITICAL: must rebuild after code changes!)
docker-compose down
docker-compose build --no-cache
docker-compose up -d

# View logs
docker-compose logs -f web

# Access running container
docker exec -it boomdeal /bin/bash
```

### Database Operations

#### Backup
```bash
# From local
docker exec boomdeal-test_db_1 pg_dump -U carspro carscraperpro > backup_$(date +%Y%m%d).sql

# Restore
docker exec -i boomdeal-test_db_1 psql -U carspro carscraperpro < backup.sql
```

#### Django Database Management
```bash
# Create migrations
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Create database dump (Django fixtures)
python manage.py dumpdata > backup.json

# Load fixtures
python manage.py loaddata backup.json
```

## Critical Deployment Notes

### THE DEPLOYMENT KUFFUFFLE

**CRITICAL ISSUE**: Docker images on servers become stale when code is updated via git pull.

**The Problem**:
1. You update code locally and push to git ✓
2. You SSH to server and `git pull` ✓
3. The git working directory is updated ✓
4. BUT Docker containers are still running OLD code! ✗

**Why**: Docker builds a static image at build time. Pulling new code doesn't automatically rebuild the image.

**The Solution**: ALWAYS rebuild Docker images after pulling code:
```bash
# Test server
cd /root/boomdeal-test
git pull origin test-env
docker-compose -f docker-compose.test.yaml down
docker-compose -f docker-compose.test.yaml build --no-cache  # MUST DO THIS
docker-compose -f docker-compose.test.yaml up -d

# Production server
cd /root/boomdeal-prod
git pull origin master
docker-compose down
docker-compose build --no-cache  # MUST DO THIS
docker-compose up -d
```

**To verify deployment is fresh**:
```bash
# Check when image was built
docker inspect <container_name> --format='{{.Created}}'

# Check latest commit time
git log -1 --format="%H %ai"

# Image created time should be AFTER latest commit time
```

### Environment Configuration

The build uses different configurations based on `ANGULAR_ENV` in `.env`:
- `ANGULAR_ENV=local` → uses `environment.ts` (http://localhost:8000)
- `ANGULAR_ENV=test` → uses `environment.test.ts` (http://test.boomdeal.net:8080)
- `ANGULAR_ENV=production` → uses `environment.prod.ts` (https://boomdeal.net)

API endpoints are versioned: `/api/v1/` for all REST endpoints.

### Branch Strategy
- `master` - Production branch (deployed to boomdeal.net)
- `test-env` - Test/staging branch (deployed to test.boomdeal.net:8080)
- `feature/*` - Feature branches (local development)

Current production setup:
- **Test server**: `/root/boomdeal-test` on `test-env` branch (port 8080)
- **Production server**: `/root/boomdeal-prod` on `master` branch (ports 80/443)

## Multi-Agent System Architecture

See `.kiro/MULTI_AGENT_ARCHITECTURE_NOTES.md` for detailed documentation on:
- Google ADK agent types (Agent, SequentialAgent, ParallelAgent, LoopAgent)
- Tool system (FunctionTool, AgentTool, LongRunningFunctionTool)
- State management and session persistence
- Django integration patterns for async/await

Key files:
- `apps/api/agent_models_v2.py` - Agent definitions
- `apps/api/conversation_agent_adk.py` - Main conversation orchestrator
- `apps/api/brand_matcher.py` - BM25 fuzzy brand matching
- `apps/api/views/multi_agent_chat_views.py` - REST API endpoints

## API Endpoints

All REST endpoints are under `/api/v1/`. See `apps/api/urls.py` for complete list:

### Main Endpoints
- `GET /api/v1/cars/` - List cars with filters
- `GET /api/v1/brands/` - List brands
- `POST /api/v1/search/search/` - Advanced search
- `POST /api/v1/chat/` - Simple chat (legacy)
- `POST /api/v1/agent-chat/` - Multi-agent chat (new)
- `POST /api/auth/login` - JWT authentication

### Frontend API Configuration
Frontend uses environment-specific API URLs:
- Local: `http://localhost:8000/api/v1/`
- Test: `http://test.boomdeal.net:8080/api/v1/`
- Production: `https://boomdeal.net/api/v1/`

## Testing

### Backend Tests
```bash
# Run specific test file
python manage.py test apps.api.test_agents

# Run all tests
python manage.py test

# Run with coverage
coverage run --source='.' manage.py test
coverage report
```

### Frontend Tests
```bash
cd client
npm test
```

## Troubleshooting

### "Changes not showing on server"
→ You forgot to rebuild Docker images. See "Critical Deployment Notes" above.

### Celery tasks not running
→ Check Celery worker is running: `docker-compose logs celery`

### Database connection errors
→ Ensure PostgreSQL container is running and migrations are applied

### Angular build fails
→ Check `ANGULAR_ENV` in `.env` file
→ Verify `client/package.json` dependencies are installed

### Multi-agent chat errors
→ Check `.kiro/MULTI_AGENT_ARCHITECTURE_NOTES.md` for Django + ADK async patterns
→ Ensure all async functions use proper event loop handling

## Project-Specific Conventions

1. **Brand Normalization**: Brand names are normalized to handle variations (e.g., "mercedes" → "Mercedes-Benz")
2. **Fuzzy Matching**: BM25 algorithm used for brand matching in chat queries
3. **Async Django Views**: Multi-agent chat uses async views with ADK integration
4. **Celery Queues**:
   - `default` - General tasks
   - `scraping` - Web scraping jobs
   - `data_processing` - Data transformation
   - `maintenance` - Cleanup and optimization

5. **Static Files**: Brand logos stored in `static/` directory, copied to nginx during build

## Important Files to Review

- `Dockerfile` - Multi-stage build (frontend + backend)
- `start.sh` - Container startup script (migrations, celery, nginx, gunicorn)
- `docker-compose.yaml` / `docker-compose.test.yaml` - Service orchestration
- `.env.example.*` - Environment templates for local/test/prod
- `requirements.txt` - Python dependencies
- `client/angular.json` - Angular build configurations
