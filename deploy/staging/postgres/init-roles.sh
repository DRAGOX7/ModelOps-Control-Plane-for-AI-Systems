#!/usr/bin/env bash
set -euo pipefail

password_file=/run/secrets/state_database_password
[[ -r "$password_file" ]] || { echo "state database password secret is missing" >&2; exit 1; }
password="$(cat "$password_file")"
[[ -n "$password" ]] || { echo "state database password secret is blank" >&2; exit 1; }

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=state_password="$password" --set=db_name="$POSTGRES_DB" \
  --file=/docker-entrypoint-initdb.d/01-modelops-roles.sql
