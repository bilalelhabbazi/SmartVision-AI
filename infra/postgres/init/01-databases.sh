#!/bin/sh
# Exécuté une seule fois, à la création du volume postgres-data.
set -eu

create_db() {
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
    -v db="$1" -v usr="$2" -v pwd="$3" <<'SQL'
CREATE ROLE :"usr" LOGIN PASSWORD :'pwd';
CREATE DATABASE :"db" OWNER :"usr";
REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
SQL
}

create_db "$APP_DB_NAME" "$APP_DB_USER" "$APP_DB_PASSWORD"
create_db "$MLFLOW_DB_NAME" "$MLFLOW_DB_USER" "$MLFLOW_DB_PASSWORD"
