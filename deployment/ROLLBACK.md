# Rollback Procedures

Canonical reference: `docs/OPERATIONS.md`

## Quick Reference

### Production Rollback

```bash
# Connect to the production host using credentials from your secret manager

# Navigate to deployment
cd /path/to/boomdeal-prod

# Option 1: Rollback to previous commit
git log --oneline -5  # Find the commit to rollback to
git checkout <previous-commit-hash>
docker compose up -d --force-recreate web celery_worker celery_beat

# Option 2: Rollback to previous Docker image tag
docker pull ghcr.io/mahdisepirashidi/car-scraper-pro:<previous-tag>
# Update compose image tag, then:
docker compose up -d --force-recreate web celery_worker celery_beat
```

### Test Environment Rollback

```bash
cd /path/to/boomdeal-test

git log --oneline -5
git checkout <previous-commit-hash>
docker compose -f docker-compose.test.yaml up -d --force-recreate web celery_worker celery_beat
```

## Health Check After Rollback

```bash
# Check containers are running
docker compose ps

# Check application health
curl -f https://boomdeal.net/api/v1/landing/wizard/makes?city=Muscat

# Check logs for errors
docker compose logs --tail=50 web
```

## Database Rollback

**WARNING:** Database rollbacks are destructive. Only perform if necessary.

```bash
# Create backup BEFORE any changes
docker exec boomdeal_db_1 pg_dump -U carspro carscraperpro > backup_$(date +%Y%m%d_%H%M%S).sql

# Restore from backup
cat backup_YYYYMMDD_HHMMSS.sql | docker exec -i boomdeal_db_1 psql -U carspro carscraperpro
```

## Common Rollback Scenarios

### 1. Bad Code Deployment

```bash
# Find last working commit
git log --oneline -10

# Checkout and redeploy
git checkout <good-commit>
docker compose up -d --force-recreate web celery_worker celery_beat
```

### 2. Database Migration Issue

```bash
# Restore from backup (see Database Rollback above)

# Or run reverse migration
docker exec boomdeal python manage.py migrate <app_name> <previous_migration_number>
```

### 3. Configuration Error

```bash
# Fix .env file
vim .env

# Restart containers
docker compose up -d --force-recreate web celery_worker celery_beat
```

## Prevention: Pre-Deployment Checklist

- [ ] Run tests locally: `python manage.py test`
- [ ] Check migrations: `python manage.py showmigrations`
- [ ] Review changes: `git diff HEAD~1`
- [ ] Deploy to test first
- [ ] Monitor logs after deployment

## Emergency Contacts

For deployment issues, check:
1. GitHub Actions workflow logs
2. Server logs: `docker compose logs`
3. Application logs in container

## Explicitly Banned

- `docker compose down -v`
- `docker-compose down -v`
