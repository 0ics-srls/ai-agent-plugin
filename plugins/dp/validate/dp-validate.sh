#!/usr/bin/env bash
# Runs a package folder through the Host's own registration stages, locally, with nothing but docker.
#   dp-validate.sh <package-dir> [--quick]
#     --quick   manifest, static checks and compile only (seconds, no docker build, no database)
# Images: the validator is built FROM the Data Platform API image (DP_IMAGE_REGISTRY / DP_VERSION, as in the dev stack's .env),
# so its checks are the code of the Host version you target. Exit code 0 = passed.
# Reads DP_IMAGE_REGISTRY, DP_VERSION, DP_ALLOWED_ORG, DP_GIT_TOKEN from the environment, else from $DP_STACK_DIR/.env (default ~/.dp-dev-stack).
set -euo pipefail
export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*'
# Docker on Windows (Git Bash) needs C:/... paths; elsewhere pwd is right.
native() { (cd "$1" && { pwd -W 2>/dev/null || pwd; }); }
here="$(native "$(dirname "$0")")"
pkg="${1:?usage: dp-validate.sh <package-dir> [--quick]}"; shift
[[ -f "$pkg/dataplatform.json" ]] || { echo "No dataplatform.json in $pkg" >&2; exit 2; }

stack_env="${DP_STACK_DIR:-$HOME/.dp-dev-stack}/.env"
from_env() { [[ -f "$stack_env" ]] && grep -E "^$1=" "$stack_env" | tail -1 | cut -d= -f2- || true; }
DP_IMAGE_REGISTRY="${DP_IMAGE_REGISTRY:-$(from_env DP_IMAGE_REGISTRY)}"; DP_IMAGE_REGISTRY="${DP_IMAGE_REGISTRY:-localhost/dataplatform}"
DP_VERSION="${DP_VERSION:-$(from_env DP_VERSION)}"; DP_VERSION="${DP_VERSION:-1.0.0}"
DP_ALLOWED_ORG="${DP_ALLOWED_ORG:-$(from_env DP_ALLOWED_ORG)}"; DP_ALLOWED_ORG="${DP_ALLOWED_ORG:-your-org}"
DP_GIT_TOKEN="${DP_GIT_TOKEN:-$(from_env DP_GIT_TOKEN)}"

api_image="$DP_IMAGE_REGISTRY/dataplatform-api:$DP_VERSION"
docker image inspect "$api_image" >/dev/null 2>&1 || docker pull "$api_image" >/dev/null || { echo "Image $api_image not found: see the dev-stack page (images)." >&2; exit 2; }
api_id=$(docker image inspect -f '{{.Id}}' "$api_image" | sed 's/^sha256://' | cut -c1-12)
validator="dp-validate:$DP_VERSION-$api_id"
contract="dp-validate-contract:1.2.9"
if ! docker image inspect "$validator" >/dev/null 2>&1; then
  echo "Building $validator (once per Host image) ..."
  docker build -q --build-arg "DP_API_IMAGE=$api_image" -t "$validator" "$here" >/dev/null
fi
if ! docker image inspect "$contract" >/dev/null 2>&1; then
  echo "Building $contract (once) ..."
  docker build -q -t "$contract" "$here/contract" >/dev/null
fi

pkg_abs="$(native "$pkg")"
repo_name="$(basename "$(cd "$pkg" && pwd)")"
run_id="dpv-$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')"
hex() { od -An -N16 -tx1 /dev/urandom | tr -d ' \n'; }

quick=0; [[ " $* " == *" --quick "* ]] && quick=1
cleanup() { docker rm -f "$run_id-pg" >/dev/null 2>&1 || true; docker network rm "$run_id" >/dev/null 2>&1 || true; }
trap cleanup EXIT
admin_conn=""
if [[ $quick -eq 0 ]]; then
  # A throwaway Postgres set up exactly like the platform's data database (the dev stack's init scripts).
  docker network create "$run_id" >/dev/null
  admin_pw=$(hex)
  docker run -d --name "$run_id-pg" --network "$run_id" --network-alias pg \
    -e POSTGRES_PASSWORD="$(hex)" -e POSTGRES_USER=postgres -e POSTGRES_DB=dataplatform_control \
    -e DP_CONTROL_PASSWORD="$(hex)" -e DP_ELSA_PASSWORD="$(hex)" -e DP_DATASETS_ADMIN_PASSWORD="$admin_pw" \
    -e DP_GATEWAY_PASSWORD="$(hex)" -e PROCMON_DB_PASSWORD="$(hex)" \
    -v "$here/../dev-stack/postgres-init:/docker-entrypoint-initdb.d:ro" pgvector/pgvector:pg17 >/dev/null
  ready=""
  for _ in $(seq 1 90); do
    ready=$(docker exec "$run_id-pg" psql -h 127.0.0.1 -U postgres -d dataplatform_data -tAc "SELECT 1 FROM pg_roles WHERE rolname = 'dp_audit_client'" 2>/dev/null || true)
    [[ "$ready" == 1 ]] && break; sleep 1
  done
  [[ "$ready" == 1 ]] || { echo "The throwaway Postgres did not start:" >&2; docker logs "$run_id-pg" 2>&1 | tail -20 >&2; exit 2; }
  admin_conn="Host=pg;Port=5432;Database=dataplatform_data;Username=dp_datasets_admin;Password=$admin_pw"
fi

args=(/pkg); net=()
if [[ $quick -eq 1 ]]; then args+=(--quick); else net=(--network "$run_id"); fi
docker run --rm "${net[@]}" \
  -v "$pkg_abs:/pkg:ro" -v /var/run/docker.sock:/var/run/docker.sock \
  -e DP_ADMIN_CONN="$admin_conn" -e DP_PG_HOST=pg -e DP_NETWORK="$run_id" -e DP_CONTRACT_IMAGE="$contract" \
  -e DP_ALLOWED_ORG="$DP_ALLOWED_ORG" -e DP_REPO_NAME="$repo_name" -e DP_GIT_TOKEN="$DP_GIT_TOKEN" \
  "$validator" "${args[@]}"
