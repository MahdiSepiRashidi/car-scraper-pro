# Security Remediation Guide

## Overview

This document outlines security considerations for the BoomDeal car scraper project and provides guidance for credential management.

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
