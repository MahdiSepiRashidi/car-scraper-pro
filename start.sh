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
exec gunicorn carscraperpro.wsgi:application --bind 0.0.0.0:8000
