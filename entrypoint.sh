#!/bin/bash
echo "Waiting for PostgreSQL to be available..."
while ! nc -z db 5432; do
  sleep 1
done

echo "PostgreSQL started"

# Run migrations
echo "Apply database migrations"
python manage.py migrate --noinput

# Start the Django server
exec "$@"

