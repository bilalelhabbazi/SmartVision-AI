#!/bin/sh
# Donne un rôle à un compte existant. Volontairement impossible depuis l'application web.
# docker compose exec postgres sh /scripts/role.sh adresse@exemple.com ADMIN
set -eu
email="${1:?Usage : role.sh <e-mail> <ADMIN|USER>}"
role="${2:?Usage : role.sh <e-mail> <ADMIN|USER>}"
case "$role" in ADMIN|USER) ;; *) echo "Rôle inconnu : $role (ADMIN ou USER)" >&2; exit 1 ;; esac

found=$(psql -qtAX -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$APP_DB_NAME" -v email="$email" -v role="$role" <<'SQL'
UPDATE users SET role = :'role' WHERE email = lower(:'email') RETURNING 1;
SQL
)
if [ -z "$found" ]; then
  echo "Aucun compte avec cet e-mail. Créez-le d'abord dans l'application." >&2
  exit 1
fi
echo "Rôle $role enregistré."
