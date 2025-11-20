# DEPLOYMENT GUIDE

## Understanding Docker Multi-Stage Builds

This project uses Docker multi-stage builds that combine Angular (frontend) and Django (backend):

1. **Stage 1**: Compiles Angular to static JavaScript files (baked into image)
2. **Stage 2**: Copies compiled frontend + Django code into final image

**CRITICAL**: Frontend JavaScript is compiled at BUILD time and frozen into the Docker image.

## Common Deployment Mistakes

### ❌ WRONG: Pull + Restart
```bash
git pull origin master
docker-compose restart  # This DOES NOT rebuild images!
```
**Problem**: Uses old Docker images with stale JavaScript (could be 22+ hours old)

### ✅ CORRECT: Pull + Rebuild + Restart
```bash
git pull origin master
docker-compose down
docker-compose build --no-cache  # Recompiles frontend!
docker-compose up -d
```

## Automated Deployment Script

Use the provided `deploy.sh` script for one-command deployments:

```bash
# Deploy to test server
./deploy.sh test test-env

# Deploy to production
./deploy.sh prod master
```

### What the Script Does:
1. ✅ Checks disk space (cleans if >85% full)
2. ✅ Pulls latest code from specified branch
3. ✅ Stops containers
4. ✅ Rebuilds images with `--no-cache` (~10 min)
5. ✅ Starts containers
6. ✅ Verifies deployment with health check

## Branch Strategy

- `master` → Production (https://boomdeal.net)
- `test-env` → Test server (http://test.boomdeal.net:8080)
- `feature/*` → Local development

## Environment Files

Each environment has its own configuration compiled at build time:

- `client/src/environments/environment.ts` → Local (http://localhost)
- `client/src/environments/environment.test.ts` → Test (test.boomdeal.net:8080)
- `client/src/environments/environment.prod.ts` → Production (boomdeal.net)

**IMPORTANT**: Changes to environment files require a full rebuild to take effect!

## Troubleshooting

### Frontend shows old version after deployment
**Cause**: Docker images not rebuilt after code changes
**Fix**: Run `docker-compose build --no-cache && docker-compose up -d`

### Disk space errors during build
**Cause**: Docker layers filling up disk
**Fix**:
```bash
docker system prune -af
apt-get clean
```

### API 404 errors
**Cause**: Frontend calling wrong API URLs
**Fix**: Verify environment files have correct `apiUrl` (should include `/v1/`), then rebuild

### Merge conflicts during deployment
**Cause**: Local changes on server conflicting with git pull
**Fix**:
```bash
git stash  # Save local changes
git pull origin master
git stash pop  # Restore local changes if needed
```

## Health Check Endpoints

- Local: http://localhost/health/
- Test: http://test.boomdeal.net:8080/health/
- Production: https://boomdeal.net/health/

Should return: `{"status": "healthy", "service": "carscraperpro", "version": "1.0.0"}`

## Build Times

- **Full rebuild with --no-cache**: ~10 minutes (Angular + Python deps)
- **Incremental rebuild**: ~3 minutes (uses cached layers)
- **Container restart only**: ~30 seconds

**Recommendation**: Always use `--no-cache` for production deployments.

## What Went Wrong This Time (Nov 18, 2025)

### The Issues
1. **API URL mismatch**: Frontend had `/api/`, backend served `/api/v1/`
2. **Old Docker images**: 22-hour-old compiled JavaScript despite git having new code
3. **ADK improvements**: On `test-env` branch but not deployed to prod
4. **Disk space**: Test server 98% full, blocking builds

### Why It Took So Long (~60 minutes)
- Investigation time: 15 mins (understanding root cause)
- Disk cleanup: 10 mins (freeing 9GB space)
- Docker rebuilds: 30+ mins (3 servers × 10 min each)
- Git conflicts: 5 mins (environment file conflicts)

### The Fix
1. Updated environment files with `/api/v1/` URLs
2. Merged ADK improvements from `test-env` to `master`
3. Rebuilt all Docker images with `--no-cache`
4. Created `deploy.sh` automation script to prevent this in future

### Lessons Learned
- **Never** assume `docker-compose restart` updates code
- **Always** check Docker image build timestamps
- **Always** use `--no-cache` for important deployments
- **Automate** common tasks to reduce human error
