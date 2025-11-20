#!/bin/bash
echo "========================================"
echo "DEPLOYMENT START"
echo "========================================"

# 1. Pull latest code
echo "[1/4] Pulling latest changes..."
git pull origin master

# 2. Build frontend and backend images
# Use --no-cache to ensure fresh frontend build with new environment vars
echo "[2/4] Building Docker images..."
docker-compose build --no-cache

# 3. Restart services
echo "[3/4] Restarting services..."
docker-compose down
docker-compose up -d

# 4. Verify
echo "[4/4] Deployment complete. Checking logs..."
docker-compose logs --tail=20

echo "========================================"
echo "DONE! Check https://boomdeal.net/api/v1/landing/wizard/makes?city=Muscat&role=buyer"
echo "========================================"