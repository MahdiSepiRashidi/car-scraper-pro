#!/bin/sh
set -e

./wait-for-postgres.sh

echo "Running migrations..."
python manage.py migrate --noinput

if [ -f entry.py ]; then
  echo "Running entry.py..."
  python manage.py shell < entry.py &
fi


celery -A carscraperpro worker -l debug -Q default,scraping,data_processing,maintenance &
celery -A carscraperpro beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler &

service nginx start
service nginx reload

echo "Starting Gunicorn..."
exec gunicorn carscraperpro.wsgi:application --bind 0.0.0.0:8000
