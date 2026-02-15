# Security Remediation Guide

## Overview

This document outlines security considerations for the BoomDeal car scraper project and provides guidance for credential management.

## Network Exposure (Critical)

PostgreSQL and Redis must be treated as private, internal services.

- Do NOT publish Redis or Postgres to the public internet via Docker Compose `ports`.
- Only `web` should be publicly reachable (80/443).

If Redis/Postgres are exposed, automated scanners can connect and:

- Reconfigure Redis replication (`SLAVEOF`/`REPLICAOF`), making it read-only and breaking the agent.
- Attempt credential stuffing / exploit misconfigurations.

### Secure Docker Compose Defaults

In production, `docker-compose.yaml` should NOT include:

- `db.ports: ["5432:5432"]`
- `redis.ports: ["6379:6379"]`

Use Docker networking (service name `db`, `redis`) for internal connectivity.

### Host Firewall (Recommended)

On the VPS, restrict inbound traffic to:

- `22/tcp` (SSH)
- `80/tcp`, `443/tcp` (HTTP/HTTPS)

If using UFW with Docker, ensure forwarded/routed traffic is allowed so Docker-published ports work:

```bash
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw default allow routed
ufw --force enable
ufw reload
ufw status verbose
```

## CI/CD Secrets Sync (Important)

Test deployments write the server `.env` from GitHub Secrets:

- `ENV_FILE_TEST` for `/root/boomdeal-test/.env`

Production deployments do NOT overwrite `/root/boomdeal-prod/.env` by default. If you decide to manage prod `.env` via GitHub Secrets, ensure `ENV_FILE_PROD` is kept in sync with any server-side rotations (especially `DB_PASSWORD`).

## Credential Management

### GitHub Secrets (Recommended)

All sensitive credentials should be stored in GitHub Secrets and injected at deployment time. Current secrets:

- `SSH_PRIVATE_KEY` - SSH key for server access
- `GITHUB_TOKEN` - Docker registry authentication
- `ENV_FILE_PROD` - Production environment variables
- `ENV_FILE_TEST` - Test environment variables

### Environment Variables

The following environment variables contain sensitive data:

| Variable | Purpose | Rotation Frequency |
|----------|---------|-------------------|
| `SECRET_KEY` | Django cryptographic signing | Annually or if compromised |
| `OPENROUTER_API_KEY` | OpenRouter AI API authentication | As needed |
| `OPENROUTER_MODEL` | Model routing (e.g., `openai/gpt-5.2`) | As needed |
| `GOOGLE_API_KEY` | Google services | As needed |
| `DB_PASSWORD` | PostgreSQL authentication | Quarterly |

### Key Rotation Procedure

1. **Generate new Django SECRET_KEY:**
   ```bash
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

2. **Update GitHub Secrets:**
   - Go to Repository Settings → Secrets and variables → Actions
   - Update `ENV_FILE_PROD` and `ENV_FILE_TEST` with new values

3. **Rotate Google API Keys:**
   - Go to Google Cloud Console → APIs & Services → Credentials
   - Create new API key, update secrets, then disable old key

4. **Redeploy:**
   ```bash
   # Trigger deployment workflow
   git push origin master  # For production
   git push origin test-env  # For test
   ```

### Postgres Password Rotation (Production)

If you rotate `DB_PASSWORD`, note:

- `docker compose restart ...` does NOT reload `env_file` values into running containers.
- You must recreate the app containers to pick up the new password.

Example workflow:

1. Update the database user's password (inside the `db` container).
2. Update `.env` (`DB_PASSWORD=...`) on the server.
3. Recreate services:

```bash
docker compose up -d --no-deps --force-recreate web celery_worker celery_beat
```

## Best Practices

1. **Never commit `.env` files** - Add to `.gitignore`
2. **Use GitHub Secrets** for all sensitive values
3. **Rotate credentials** after any suspected breach
4. **Use separate credentials** for test and production environments
5. **Monitor API usage** in Google Cloud Console for anomalies

## Current Security Status

- [x] SSH key managed via GitHub Secrets
- [x] Environment variables injected at deploy time
- [x] Separate test and production configurations
- [ ] Regular credential rotation schedule (manual)
- [ ] API key usage monitoring (recommended)
