# BoomDeal Operations Runbook

This is the authoritative operations guide for deploy, restart, rollback, and safety rules.

## 1) Non-Negotiable Safety Rules

- Never run `docker compose down -v` (or `docker-compose down -v`).
  - It deletes volumes and can irreversibly destroy data.
- Prefer `docker compose up -d --force-recreate <services>` for safe rollout/restart.
- Stage git files explicitly; never use `git add -A`.
- Operate in low-internet mode by default (batch and minimize remote calls).

## 2) Environment Map

> Host, IP, and SSH details are operational secrets kept out of the public repo — store them in a
> private secrets manager.

- Production:
  - URL: `https://boomdeal.net`
  - Branch: `master`
- Test:
  - URL: `http://test.boomdeal.net:8080`
  - Branch: `test-env`

## 3) Deploy Decision Matrix

Use the lightest safe action:

1. **Python code/config changed (Django/Celery), frontend unchanged**
- Recreate running services from current image:
```bash
docker compose up -d --force-recreate web celery_worker celery_beat
```

2. **Frontend changed (`client/`), Dockerfile changed, or dependencies changed**
- Build new image + recreate services:
```bash
docker compose build --build-arg ANGULAR_ENV=production --build-arg NGINX=default
docker compose up -d --force-recreate web celery_worker celery_beat
```

3. **Only env/runtime value changed (`.env`)**
- Recreate impacted services:
```bash
docker compose up -d --force-recreate web celery_worker celery_beat
```

4. **Only Celery scheduler/task timing changes**
- Recreate `celery_beat` and `celery_worker` (include `web` if shared settings changed):
```bash
docker compose up -d --force-recreate celery_worker celery_beat
```

## 4) Standard Production Flow

```bash
# Connect to the production host using credentials from your secret manager
cd /path/to/boomdeal-prod
git fetch origin
git checkout master
git pull --ff-only origin master

# Choose one path from decision matrix above
docker compose up -d --force-recreate web celery_worker celery_beat
```

## 5) Post-Deploy Smoke Checks (Required)

```bash
curl -fsS https://boomdeal.net/health/
curl -fsS https://boomdeal.net/api/v1/agent-chat/health/
curl -fsS -X POST https://boomdeal.net/api/v1/agent-chat/message/ \
  -H 'Content-Type: application/json' \
  -d '{"message":"Toyota Camry 2020"}' | head -c 300
curl -fsS 'https://boomdeal.net/api/v1/landing/wizard/makes?city=Muscat' | head -c 300
```

## 6) Rollback (Safe)

Rollback code safely without deleting volumes:

```bash
cd /path/to/boomdeal-prod
git log --oneline -10
git checkout <known-good-commit>
docker compose up -d --force-recreate web celery_worker celery_beat
```

If you use image tags, set previous tag then recreate the same services.

## 7) Explicitly Banned Commands

- `docker compose down -v`
- `docker-compose down -v`
- Any command that removes production DB/Redis volumes unless explicitly approved in an emergency procedure.

## 8) Notes for Agents

- Read this file before operational actions.
- Always provide rollback command before risky deployment action.
- Prefer minimal-impact actions and avoid broad container teardown.
