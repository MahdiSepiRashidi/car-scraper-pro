# CI/CD Setup

## Automated Deployments

### Test Server
- **Trigger**: Push to `test-env` branch
- **URL**: http://test.boomdeal.net:8080
- **Workflow**: `.github/workflows/deploy-test.yml`

### Production Server
- **Trigger**: Push to `master` branch
- **URL**: https://boomdeal.net
- **Workflow**: `.github/workflows/deploy-prod.yml`

### Cleanup
- **Trigger**: Daily at 2 AM UTC or manual
- **Purpose**: Clean Docker resources, kill stuck builds
- **Workflow**: `.github/workflows/cleanup.yml`

## Setup Required

Add required secrets to GitHub repository secrets:

1. Go to repository Settings → Secrets and variables → Actions
2. Add/update:
   - `SSH_PRIVATE_KEY` (SSH key for the deployment host — host details kept in a security manager)
   - `ENV_FILE_TEST` (full test `.env` contents)

Important:
- Test deploy writes `.env` from `ENV_FILE_TEST` on every deploy.
- Production deploy does not overwrite the server-side `.env` by default.

## How It Works

1. **On Push**: GitHub Actions triggers deployment workflow
2. **Kill Stuck Builds**: Terminates any hanging Docker builds
3. **Pull Code**: Gets latest from branch
4. **Build**: Rebuilds Docker images with latest code
5. **Deploy**: Starts containers
6. **Health Check**: Verifies API is responding

## Manual Deployment

If needed, you can still deploy manually:

```bash
# Test server
./deployment/deploy.sh test test-env

# Production
./deployment/deploy.sh prod master
```

## Monitoring

Check workflow status:
- GitHub repository → Actions tab
- View logs for each deployment
- Get notifications on failures
