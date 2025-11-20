# Deployment Guide

## Build Optimizations

### Docker Build Speed Improvements
**Problem:** Initial builds took 3.8 hours due to sending 810MB context to Docker.

**Solution:**
1. **Enhanced .dockerignore** - Excluded heavy folders:
   - `client/node_modules/` (already built in separate stage)
   - `client/dist/` (rebuilt during build)
   - `staticfiles/` (collected during build)
   - `logs/` and `backups/` (not needed in container)
   - `.venv/` (local Python environment)
   
2. **Single Image Build** - Modified docker-compose to build once, reuse 3x:
   - `web` service builds the image
   - `celery_worker` and `celery_beat` reuse same image
   - Saves ~20 minutes per deployment

**Result:** Build time reduced from 3.8 hours to ~10 minutes.

## Deployment Scripts

### Test Server
```bash
./deployment/deploy_test.sh
```
- Deploys to test.boomdeal.net:8080
- Branch: test-env
- Uses docker-compose.test.yaml

### Production Server
```bash
./deployment/deploy_production.sh
```
- Deploys to boomdeal.net
- Branch: master
- Uses docker-compose.yaml

## Server Access

**SSH:** `ssh -p 2222 root@54.38.212.94`

**Paths:**
- Test: `/root/boomdeal-test`
- Prod: `/root/boomdeal-prod`

## Common Issues

### Issue: Container has old code after git pull
**Solution:** Rebuild image, don't just restart
```bash
docker-compose -f docker-compose.test.yaml build web
docker-compose -f docker-compose.test.yaml up -d
```

### Issue: Port conflicts
**Test uses:** 8080 (web), 5433 (db), 6380 (redis)
**Prod uses:** 80/443 (web), 5432 (db), 6379 (redis)

### Issue: Disk space
Check before deploy: `df -h /`
Clean if needed: `docker system prune -af`
