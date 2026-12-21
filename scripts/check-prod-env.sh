#!/usr/bin/env bash
# `make prod-up` guard: refuse to expose the stack while secrets in .env are empty or still the
# example values from .env.example. Prints variable names only, never values.
set -u
ENV_FILE="${1:-.env}"
EXAMPLE_FILE="${2:-.env.example}"

# Last assignment of $1 in file $2, with surrounding double quotes stripped.
value() {
  local v
  v="$(grep -E "^$1=" "$2" 2>/dev/null | tail -n 1 | cut -d= -f2-)"
  v="${v#\"}"
  echo "${v%\"}"
}

bad=()
for name in JWT_SECRET ADMIN_PASSWORD DEMO_PASSWORD POSTGRES_PASSWORD; do
  v="$(value "$name" "$ENV_FILE")"
  example="$(value "$name" "$EXAMPLE_FILE")"
  if [ -z "$v" ] || [ "$v" = "$example" ] || [ "$v" = "dev-insecure-secret" ]; then
    bad+=("$name")
  fi
done

if [ ${#bad[@]} -gt 0 ]; then
  echo "Refusing to start the production stack: ${bad[*]} in $ENV_FILE is empty or the .env.example value."
  echo "Set real values (e.g. openssl rand -hex 32). After changing ADMIN_PASSWORD or DEMO_PASSWORD"
  echo "run make reset-passwords; after changing POSTGRES_PASSWORD also change it in the database."
  exit 1
fi
