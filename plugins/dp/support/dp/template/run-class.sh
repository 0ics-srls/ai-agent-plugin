#!/usr/bin/env bash
# Runs one class of a package by hand, with a scratch dataset when it needs one (steps with db: dataset).
#   run-class.sh <package-dir> <step> '<json params>' [--db]
# Builds classes/<step>, sends {"_action":"run", ...params} on stdin, prints the class's stdout.
# Idempotency: compare the written.* metrics of the class result (the 2nd run must report 0), not the row totals.
# --db: starts a throwaway Postgres, creates ds_<name> owned by ds_<name>_rw, applies schema/migrations as the Host does,
#       adds "connString" to the params, prints the row counts of the dataset tables after the run, then removes it.
#       Keep the Postgres for a second run (idempotency check): DP_KEEP_DB=1; remove it later: docker rm -f dp-runclass-pg.
# Free sources only: this calls whatever the class calls. Never prints a password of yours (the scratch one is random).
set -euo pipefail
export MSYS_NO_PATHCONV=1
pkg="${1:?usage: run-class.sh <package-dir> <step> '<json params>' [--db]}"
pkg=$(cd "$pkg" && { pwd -W 2>/dev/null || pwd; })   # Docker on Windows (Git Bash) needs C:/... paths
step="${2:?step}"; params="${3:-{\}}"; db="${4:-}"
py=$(command -v python3 || command -v python)
name=$("$py" -c "import json,sys;print(json.load(sys.stdin)['name'])" < "$pkg/dataplatform.json")
schema="ds_${name//-/_}"; role="${schema}_rw"; image="dp-runclass/$name-$step:dev"; net=dp-runclass; pg=dp-runclass-pg
docker build -q -t "$image" "$pkg/classes/$step" >/dev/null
run_args=(-i --rm -e LOG_LEVEL=Information -e EXECUTION_ID=00000000-0000-0000-0000-000000000001)
if [[ "$db" == --db ]]; then
  pw=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
  docker network inspect $net >/dev/null 2>&1 || docker network create $net >/dev/null
  if ! docker container inspect $pg >/dev/null 2>&1; then
    docker run -d --name $pg --network $net -e POSTGRES_PASSWORD="$pw" pgvector/pgvector:pg17 >/dev/null
    until docker exec $pg pg_isready -U postgres -q 2>/dev/null; do sleep 1; done; sleep 2
    docker exec -i $pg psql -q -v ON_ERROR_STOP=1 -U postgres >/dev/null <<SQL
CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE ROLE $role LOGIN PASSWORD '$pw'; CREATE SCHEMA $schema AUTHORIZATION $role;
SQL
    for m in "$pkg"/schema/migrations/*.sql; do
      { printf 'BEGIN; SET LOCAL ROLE %s; SET LOCAL search_path = %s, public;\n' "$role" "$schema"; cat "$m"; printf '\n;\nCOMMIT;\n'; } \
        | docker exec -i $pg psql -q -v ON_ERROR_STOP=1 -U postgres >/dev/null || { echo "migration failed: $m" >&2; exit 1; }
    done
    docker exec $pg psql -q -U postgres -c "ALTER ROLE $role PASSWORD '$pw'" >/dev/null
    echo "$pw" | docker exec -i $pg sh -c 'cat > /tmp/pw'
  fi
  pw=$(docker exec $pg cat /tmp/pw)
  conn="Host=$pg;Port=5432;Database=postgres;Username=$role;Password=$pw"
  params=$(printf '%s' "$params" | CONN="$conn" python -c "import json,os,sys;p=json.load(sys.stdin);p['connString']=os.environ['CONN'];print(json.dumps(p))")
  run_args+=(--network "$net")
fi
line=$(printf '%s' "$params" | "$py" -c "import json,sys;p=json.load(sys.stdin);p.update({'_action':'run','_meta':{'executionId':'00000000-0000-0000-0000-000000000001'}});print(json.dumps(p))")
set +e; printf '%s\n' "$line" | docker run "${run_args[@]}" "$image"; code=$?; set -e
echo "exit $code" >&2
if [[ "$db" == --db ]]; then
  tables=$(docker exec $pg psql -U postgres -At -c "SELECT tablename FROM pg_tables WHERE schemaname = '$schema' ORDER BY 1")
  for t in $tables; do echo "$t: $(docker exec $pg psql -U postgres -At -c "SELECT count(*) FROM $schema.$t") rows in total" >&2; done
  [[ "${DP_KEEP_DB:-}" == 1 ]] || { docker rm -f $pg >/dev/null; docker network rm $net >/dev/null; }
fi
docker rmi "$image" >/dev/null 2>&1 || true
exit $code
