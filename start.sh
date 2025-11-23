#!/bin/sh
set -e

./wait-for-postgres.sh

echo "Running migrations..."
python manage.py migrate --noinput

echo "Starting nginx..."
nginx -g 'daemon off;' &

echo "Starting Gunicorn..."
exec gunicorn carscraperpro.wsgi:application \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --workers 3 \
    --worker-class gthread \
    --threads 3
