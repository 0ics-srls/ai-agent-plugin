#!/usr/bin/env bash
# Runs ONCE, on an empty data volume, as the bootstrap superuser (docker-entrypoint-initdb.d).
# Databases: dataplatform_control (made by POSTGRES_DB), dataplatform_data (package datasets ds_<name>_vN), dataplatform_elsa, procmon.
# Each application logs in with its own least-privilege role; the passwords come from .env through the postgres service.
set -Eeo pipefail
: "${DP_CONTROL_PASSWORD:?}" "${DP_ELSA_PASSWORD:?}" "${DP_DATASETS_ADMIN_PASSWORD:?}" "${DP_GATEWAY_PASSWORD:?}" "${PROCMON_DB_PASSWORD:?}"

psql -v ON_ERROR_STOP=1 --no-psqlrc --username "$POSTGRES_USER" --dbname postgres \
  -v dp_control_password="$DP_CONTROL_PASSWORD" \
  -v dp_elsa_password="$DP_ELSA_PASSWORD" \
  -v dp_datasets_admin_password="$DP_DATASETS_ADMIN_PASSWORD" \
  -v dp_gateway_password="$DP_GATEWAY_PASSWORD" \
  -v procmon_password="$PROCMON_DB_PASSWORD" <<'SQL'
SELECT 'CREATE DATABASE dataplatform_data' WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'dataplatform_data') \gexec
SELECT 'CREATE DATABASE dataplatform_elsa' WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'dataplatform_elsa') \gexec
SELECT format('CREATE ROLE %I', r) FROM unnest(ARRAY['dp_control','dp_elsa','dp_datasets_admin','dp_gateway','procmon']) AS r
 WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) \gexec
ALTER ROLE dp_control        LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'dp_control_password';
ALTER ROLE dp_elsa           LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'dp_elsa_password';
ALTER ROLE dp_datasets_admin LOGIN NOSUPERUSER NOCREATEDB CREATEROLE   NOREPLICATION NOBYPASSRLS PASSWORD :'dp_datasets_admin_password';
ALTER ROLE dp_gateway        LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'dp_gateway_password';
ALTER ROLE procmon           LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'procmon_password';
ALTER DATABASE dataplatform_control OWNER TO dp_control;
ALTER DATABASE dataplatform_elsa    OWNER TO dp_elsa;
ALTER DATABASE dataplatform_data    OWNER TO dp_datasets_admin;
REVOKE ALL ON DATABASE dataplatform_elsa FROM PUBLIC;
SELECT 'CREATE DATABASE procmon OWNER procmon' WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'procmon') \gexec
REVOKE ALL ON DATABASE procmon FROM PUBLIC;
SQL

psql -v ON_ERROR_STOP=1 --no-psqlrc --username "$POSTGRES_USER" --dbname dataplatform_data -f /docker-entrypoint-initdb.d/sql/data-db-setup.sql
