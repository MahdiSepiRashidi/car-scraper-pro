#!/bin/sh
set -e

./wait-for-postgres.sh

echo "Running migrations..."
python manage.py migrate --noinput

if [ -f entry.py ]; then
  echo "Running entry.py..."
  python manage.py shell < entry.py &
fi

service nginx start
service nginx reload

echo "Starting Gunicorn..."
# Using --timeout 120 to handle slow responses on overloaded server
# Using --workers 3 (2 * CPU + 1 is standard, assuming 1 CPU for small instance)
# Using --worker-class gthread to handle concurrent requests better
exec gunicorn carscraperpro.wsgi:application \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --workers 3 \
    --worker-class gthread \
    --threads 3
