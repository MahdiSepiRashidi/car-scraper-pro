#!/bin/sh
set -e

HOST=${DB_HOST:-pg_db}
PORT=${DB_PORT:-5432}

echo "Waiting for Postgres at $HOST:$PORT..."

while ! pg_isready -h "$HOST" -p "$PORT" -q; do
    echo "$(date) - still waiting..."
    sleep 2
done

echo "Postgres is ready!"
exec "$@"
