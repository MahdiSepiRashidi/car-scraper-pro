#!/bin/bash
# PostgreSQL Backup Script
# Creates both pg_dump SQL backup and Django JSON fixture

set -e

# Load environment variables
if [ -f .env ]; then
    export $(cat .env | grep -v '^#' | xargs)
fi

# Default values
DB_NAME=${DB_NAME:-carscraperpro}
DB_USER=${DB_USER:-postgres}
DB_HOST=${DB_HOST:-localhost}
DB_PORT=${DB_PORT:-5432}

# Create backups directory
BACKUP_DIR="backups"
mkdir -p "$BACKUP_DIR"

# Timestamp for backup files
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")

echo "=========================================="
echo "PostgreSQL Backup Script"
echo "=========================================="
echo "Database: $DB_NAME"
echo "Host: $DB_HOST:$DB_PORT"
echo "User: $DB_USER"
echo "=========================================="

# 1. Create PostgreSQL dump (SQL format)
echo ""
echo "Creating PostgreSQL dump..."
PGPASSWORD=$DB_PASSWORD pg_dump \
    -h "$DB_HOST" \
    -p "$DB_PORT" \
    -U "$DB_USER" \
    -d "$DB_NAME" \
    -F c \
    -f "$BACKUP_DIR/postgres_backup_${TIMESTAMP}.dump"

echo "✓ PostgreSQL dump created: $BACKUP_DIR/postgres_backup_${TIMESTAMP}.dump"

# 2. Create Django JSON fixture
echo ""
echo "Creating Django JSON fixture..."
uv run python manage.py dumpdata \
    --natural-foreign \
    --natural-primary \
    --indent 2 \
    --exclude contenttypes \
    --exclude auth.permission \
    --exclude admin.logentry \
    --exclude sessions.session \
    -o "$BACKUP_DIR/django_backup_${TIMESTAMP}.json"

echo "✓ Django JSON backup created: $BACKUP_DIR/django_backup_${TIMESTAMP}.json"

# 3. Get backup sizes
echo ""
echo "=========================================="
echo "Backup Summary"
echo "=========================================="
ls -lh "$BACKUP_DIR/postgres_backup_${TIMESTAMP}.dump" "$BACKUP_DIR/django_backup_${TIMESTAMP}.json"

# 4. Keep only last 7 backups
echo ""
echo "Cleaning old backups (keeping last 7)..."
cd "$BACKUP_DIR"
ls -t postgres_backup_*.dump | tail -n +8 | xargs -r rm
ls -t django_backup_*.json | tail -n +8 | xargs -r rm
cd ..

echo ""
echo "✓ Backup completed successfully!"
echo "=========================================="
