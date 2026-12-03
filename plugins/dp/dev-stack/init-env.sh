#!/usr/bin/env bash
# Writes .env next to this script from .env.example: every __HEX__ becomes 24 random bytes in hex, every __KEY__ base64 of 32 random bytes.
# An existing .env is never overwritten (its secrets are already in the volumes). Prints no secret.
#   ./init-env.sh [--org <github-org>]
set -euo pipefail
cd "$(dirname "$0")"
org=""
[[ "${1:-}" == "--org" ]] && org="${2:?--org needs a value}"
if [[ -f .env ]]; then
  echo ".env exists: kept. Delete it only together with the volumes (docker compose down -v)."
  exit 0
fi
hex() { od -An -N24 -tx1 /dev/urandom | tr -d ' \n'; }
key() { head -c 32 /dev/urandom | base64 | tr -d '\n'; }
umask 077
while IFS= read -r line || [[ -n "$line" ]]; do
  while [[ "$line" == *__HEX__* ]]; do line="${line/__HEX__/$(hex)}"; done
  while [[ "$line" == *__KEY__* ]]; do line="${line/__KEY__/$(key)}"; done
  [[ -n "$org" && "$line" == DP_ALLOWED_ORG=* ]] && line="DP_ALLOWED_ORG=$org"
  printf '%s\n' "$line"
done < .env.example > .env
echo ".env written. Console user: $(grep '^PLATFORM_ADMIN_USERNAME=' .env | cut -d= -f2); its password is PLATFORM_ADMIN_PASSWORD in .env."
