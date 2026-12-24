#!/usr/bin/env bash
# Generate installation-local migrations, apply them, and perform other
# idempotent database/static setup.
set -euo pipefail

BACKEND_DIR="${BACKEND_DIR:-/app}"
DATA_DIR="${DATA_DIR:-/var/tmp/core-stack-data}"
SEED_FILE="${SEED_FILE:-$BACKEND_DIR/installation/seed/seed_data.json}"
SEED_MARKER="$DATA_DIR/.database_seeded"

cd "$BACKEND_DIR"

ensure_local_migration_packages() {
    find . -maxdepth 2 -name "apps.py" -type f -print0 |
        while IFS= read -r -d '' apps_file; do
            migration_dir="$(dirname "$apps_file")/migrations"
            mkdir -p "$migration_dir"
            touch "$migration_dir/__init__.py"
        done
}

reset_local_migrations() {
    echo "Resetting installation-local Django migrations..."
    find . -path "*/migrations/*.py" -not -name "__init__.py" -delete
    find . -path "*/migrations/*.pyc" -delete
}

# Prints 1 if the database has a record of applied migrations.
database_has_migrations() {
    python manage.py shell -c "from django.db import connection; print(int('django_migrations' in connection.introspection.table_names()))" |
        tail -n 1
}

# Django records applied migrations by name. In an existing database a new
# 0001_initial counts as applied, and its changes are skipped.
if [ "${RESET_LOCAL_MIGRATIONS:-0}" = "1" ]; then
    if [ "$(database_has_migrations)" = "0" ]; then
        reset_local_migrations
    else
        echo "Keeping the migrations: the database is not empty (RESET_LOCAL_MIGRATIONS=1)."
    fi
fi

ensure_local_migration_packages

echo "Generating installation-local Django migrations..."
python manage.py makemigrations --skip-checks

echo "Reviewing the Django migration plan..."
python manage.py migrate --plan --skip-checks

echo "Applying Django migrations (including restored initial tables)..."
python manage.py migrate --fake-initial --noinput --skip-checks

echo "Checking that the database has all tables and columns of the models..."
database_complete=1
python manage.py shell <<'PY' || database_complete=0
import sys
from django.apps import apps
from django.db import connection

missing = []
with connection.cursor() as cursor:
    tables = set(connection.introspection.table_names(cursor))
    for model in apps.get_models(include_auto_created=True):
        table = model._meta.db_table
        if not model._meta.managed or model._meta.proxy:
            continue
        if table not in tables:
            missing.append(table)
            continue
        columns = {
            column.name
            for column in connection.introspection.get_table_description(cursor, table)
        }
        missing += [
            f"{table}.{field.column}"
            for field in model._meta.local_concrete_fields
            if field.column not in columns
        ]
if missing:
    print("WARNING: The database does not have: " + ", ".join(missing))
    print(
        "The migration files are newer than the database, and Django has skipped them. "
        "Add these by hand, or start with an empty database."
    )
    sys.exit(1)
PY

echo "Collecting static files..."
python manage.py collectstatic --noinput --clear --skip-checks

if [ "${SKIP_SEED_DATA:-0}" = "1" ]; then
    echo "Skipping seed data (SKIP_SEED_DATA=1)."
elif [ "${FORCE_SEED_DATA:-0}" = "1" ] || [ ! -f "$SEED_MARKER" ]; then
    if [ -f "$SEED_FILE" ]; then
        echo "Loading seed data..."
        python manage.py loaddata --skip-checks "$SEED_FILE"
        python manage.py seed_default_plantation --skip-checks
    fi
    date -u +"%Y-%m-%dT%H:%M:%SZ" > "$SEED_MARKER"
else
    echo "Seed data already loaded; use FORCE_SEED_DATA=1 to load it again."
fi

if [ -n "${DJANGO_SUPERUSER_USERNAME:-}" ]; then
    if [ -z "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
        echo "ERROR: DJANGO_SUPERUSER_PASSWORD is required when DJANGO_SUPERUSER_USERNAME is set."
        exit 1
    fi
    echo "Ensuring the requested Django superuser exists..."
    python manage.py shell <<'PY'
import os
from django.contrib.auth import get_user_model

User = get_user_model()
username = os.environ["DJANGO_SUPERUSER_USERNAME"]
defaults = {
    "email": os.environ.get("DJANGO_SUPERUSER_EMAIL", ""),
    "is_active": True,
    "is_staff": True,
    "is_superuser": True,
    "is_superadmin": True,
}
user, created = User.objects.get_or_create(username=username, defaults=defaults)
if created:
    user.set_password(os.environ["DJANGO_SUPERUSER_PASSWORD"])
    user.save(update_fields=["password"])
    print(f"Created superuser {username}.")
else:
    print(f"Superuser {username} already exists; password was not changed.")
PY
fi

if [ "$database_complete" = "1" ]; then
    echo "Database and static setup completed."
else
    echo "WARNING: Setup finished, but the check of the tables and columns failed. See the messages above."
fi
