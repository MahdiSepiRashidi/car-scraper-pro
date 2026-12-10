# Deployment Guide

Primary operations reference: `docs/OPERATIONS.md`

## Quick Start

Deploy to test or production with one command:

```bash
# Test server
./deployment/deploy.sh test test-env

# Production server
./deployment/deploy.sh prod master
```

## How It Works

The project uses Docker multi-stage builds:
1. **Frontend**: Angular compiled to static files (baked into image at build time)
2. **Backend**: Django + Celery workers
3. **Services**: PostgreSQL, Redis, Nginx

**CRITICAL**: Frontend is compiled at BUILD time. Changes require full rebuild, not just restart.

## Mandatory Safety

- Never run `docker compose down -v` / `docker-compose down -v`.
- Use service recreation (`docker compose up -d --force-recreate ...`) instead of destructive teardown.
- For deploy mode selection (restart vs rebuild), follow `docs/OPERATIONS.md` decision matrix.

## Post-Deploy Verification (Required)

Always run these after deploy (from the server or a machine that can reach prod):

```bash
curl -fsS https://boomdeal.net/health/
curl -fsS https://boomdeal.net/api/v1/agent-chat/health/
curl -fsS -X POST https://boomdeal.net/api/v1/agent-chat/message/ \
  -H 'Content-Type: application/json' \
  -d '{"message":"Toyota Camry 2020"}' | head -c 300
```

## Build Optimizations

Build time reduced from 3.8 hours to ~10 minutes:
- Enhanced .dockerignore (excludes node_modules, logs, backups)
- Single image build reused by web, celery_worker, celery_beat
- Proper layer caching

## Server Access

Host/IP and SSH details are operational secrets kept out of the public repo — store them in a
private secrets manager. The server uses a `boomdeal-test` and `boomdeal-prod` checkout per
environment.

## Branch Strategy

- `master` → Production (https://boomdeal.net)
- `test-env` → Test server (test.boomdeal.net)
- `feature/*` → Local development

## Environment Configuration

Each environment uses different Angular build configs:
- `environment.local.ts` → Local dev
- `environment.test.ts` → Test server
- `environment.prod.ts` → Production

Set in `.env` file:
```bash
ANGULAR_ENV=test  # or prod
NGINX=default_test  # or default
```

## Common Issues

### Frontend shows old version
**Cause**: Docker images not rebuilt
**Fix**: Use deploy.sh script (includes rebuild with --no-cache)

### API 404 errors
**Cause**: Wrong API URLs in environment files
**Fix**: Verify `apiUrl` includes `/v1/`, then rebuild

### Disk space errors
**Cause**: Docker layers filling disk
**Fix**: `docker system prune -af && apt-get clean`

### Port conflicts
- Test: 8080 (web)
- Prod: 80/443 (web)

Postgres/Redis are internal-only services and should not be published publicly.
