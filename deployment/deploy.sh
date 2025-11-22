#!/bin/bash
# Automated Deployment Script for BoomDeal
# Usage: ./deploy.sh [test|prod] [branch_name]
# Example: ./deploy.sh test test-env
# Example: ./deploy.sh prod master

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
SERVER=$1
BRANCH=$2
REMOTE_HOST="root@54.38.212.94"
REMOTE_PORT="2222"

# Validate inputs
if [ -z "$SERVER" ] || [ -z "$BRANCH" ]; then
    echo -e "${RED}Usage: ./deploy.sh [test|prod] [branch_name]${NC}"
    echo "Example: ./deploy.sh test test-env"
    echo "Example: ./deploy.sh prod master"
    exit 1
fi

if [ "$SERVER" != "test" ] && [ "$SERVER" != "prod" ]; then
    echo -e "${RED}Server must be 'test' or 'prod'${NC}"
    exit 1
fi

# Set paths based on server
if [ "$SERVER" == "test" ]; then
    REMOTE_PATH="/root/boomdeal-test"
    COMPOSE_FILE="docker-compose.test.yaml"
    URL="http://test.boomdeal.net:8080"
else
    REMOTE_PATH="/root/boomdeal-prod"
    COMPOSE_FILE="docker-compose.yaml"
    URL="https://boomdeal.net"
fi

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Deploying to $SERVER server${NC}"
echo -e "${GREEN}Branch: $BRANCH${NC}"
echo -e "${GREEN}========================================${NC}"

# Step 1: Pre-flight Checks (Disk, RAM, CPU)
echo -e "\n${YELLOW}[1/6] Running pre-flight checks...${NC}"

# Check Disk Space
ssh -p $REMOTE_PORT $REMOTE_HOST "df -h | grep -E '(Filesystem|/$)'"
DISK_USAGE=$(ssh -p $REMOTE_PORT $REMOTE_HOST "df -h / | tail -1 | awk '{print \$5}' | sed 's/%//'")

if [ "$DISK_USAGE" -gt 85 ]; then
    echo -e "${YELLOW}Disk usage is ${DISK_USAGE}%. Running cleanup...${NC}"
    ssh -p $REMOTE_PORT $REMOTE_HOST "docker system prune -af && apt-get clean"
    echo -e "${GREEN}Cleanup complete${NC}"
fi

# Check RAM Usage
echo "Checking Memory..."
MEM_FREE=$(ssh -p $REMOTE_PORT $REMOTE_HOST "free -m | awk '/Mem:/ { print \$7 }'")
if [ "$MEM_FREE" -lt 500 ]; then
    echo -e "${RED}Warning: Less than 500MB RAM available ($MEM_FREE MB). Deployment might be risky.${NC}"
    # We don't exit, but we warn. The new pull-based deploy is low-memory, so it should be fine.
else
    echo -e "${GREEN}Memory OK ($MEM_FREE MB available)${NC}"
fi

# Check CPU Load
echo "Checking CPU Load..."
LOAD=$(ssh -p $REMOTE_PORT $REMOTE_HOST "cat /proc/loadavg | awk '{print \$1}'")
echo -e "${GREEN}Current Load: $LOAD${NC}"

# Step 2: Pull latest code
echo -e "\n${YELLOW}[2/6] Pulling latest code from $BRANCH...${NC}"
echo -e "\n${YELLOW}[2/7] Pulling latest code from $BRANCH...${NC}"
ssh -p $REMOTE_PORT $REMOTE_HOST "cd $REMOTE_PATH && git fetch origin && git checkout $BRANCH && git pull origin $BRANCH"

# Step 3: Stop containers
echo -e "\n${YELLOW}[3/7] Stopping containers...${NC}"
ssh -p $REMOTE_PORT $REMOTE_HOST "cd $REMOTE_PATH && docker-compose -f $COMPOSE_FILE down"

# Step 4: Pull the latest images
echo -e "\n${YELLOW}[4/7] Pulling latest images...${NC}"
ssh -p $REMOTE_PORT $REMOTE_HOST "cd $REMOTE_PATH && docker-compose -f $COMPOSE_FILE pull"

# Step 5: Start services
echo -e "\n${YELLOW}[5/7] Starting services...${NC}"
ssh -p $REMOTE_PORT $REMOTE_HOST "cd $REMOTE_PATH && docker-compose -f $COMPOSE_FILE up -d"

# Step 6: Setup Auto-Cleanup Cron Job
echo -e "\n${YELLOW}[6/7] Setting up daily Docker cleanup...${NC}"
ssh -p $REMOTE_PORT $REMOTE_HOST "echo '0 4 * * * /usr/bin/docker system prune -af --filter \"until=24h\" > /dev/null 2>&1' > /etc/cron.d/docker-prune && chmod 0644 /etc/cron.d/docker-prune"

# Step 7: Verify deployment
echo -e "\n${YELLOW}[7/7] Verifying deployment...${NC}"
sleep 10

# Check if containers are running
RUNNING=$(ssh -p $REMOTE_PORT $REMOTE_HOST "docker ps --filter 'name=boomdeal' --format '{{.Names}}: {{.Status}}'")
echo -e "${GREEN}Containers:${NC}"
echo "$RUNNING"

# Try health check
echo -e "\n${YELLOW}Testing health endpoint...${NC}"
if [ "$SERVER" == "test" ]; then
    curl -f http://test.boomdeal.net:8080/health/ || echo -e "${RED}Health check failed!${NC}"
else
    curl -f https://boomdeal.net/health/ || echo -e "${RED}Health check failed!${NC}"
fi

echo -e "\n${GREEN}========================================${NC}"
echo -e "${GREEN}Deployment to $SERVER complete!${NC}"
echo -e "${GREEN}URL: $URL${NC}"
echo -e "${GREEN}========================================${NC}"

# Show recent logs
echo -e "\n${YELLOW}Recent logs:${NC}"
ssh -p $REMOTE_PORT $REMOTE_HOST "docker logs boomdeal --tail 20 2>&1 | grep -i 'ready\|error\|started\|listening' || docker logs boomdeal --tail 5"
