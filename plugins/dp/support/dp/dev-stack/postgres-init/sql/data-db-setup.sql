-- Data database (dataplatform_data): what the superuser sets up ONCE, before any application connects.
-- Dev: docker/postgres-init/20-roles.sh runs it at init (empty pgdata). Cluster (Zalando): the one-off as `postgres`, before the first deploy
-- (docs/deploy-kubernetes.md). Idempotent. Roles dp_gateway and dp_datasets_admin must exist.
-- PUBLIC keeps CONNECT here: every dataset login ds_<name>_rw / _ro connects to this database.
\set ON_ERROR_STOP on
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS unaccent;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- The Gateway owns the row audit (AuditSchemaScript: tables + SECURITY DEFINER functions); it needs no CREATE on the database.
CREATE SCHEMA IF NOT EXISTS platform_audit AUTHORIZATION dp_gateway;
-- The audit rights of every dataset rw role go through ONE group role, so DROP ROLE <schema>_rw removes them with the membership and no
-- grant made by dp_gateway is ever left on rw for dp_datasets_admin to revoke. EXECUTE on the functions is granted by AuditSchemaScript (owner dp_gateway).
SELECT 'CREATE ROLE dp_audit_client NOLOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dp_audit_client') \gexec
GRANT USAGE ON SCHEMA platform_audit TO dp_audit_client;
-- Grantable, never used: the trigger installer (dp_gateway) grants it to <schema>_rw; dp_datasets_admin may revoke it.
GRANT dp_audit_client TO dp_gateway        WITH ADMIN TRUE, INHERIT FALSE, SET FALSE;
GRANT dp_audit_client TO dp_datasets_admin WITH ADMIN TRUE, INHERIT FALSE, SET FALSE;
-- cdm-api's dropper (NpgsqlDatasetDropper.DeleteAuditAsync) removes the audit rows of a dropped dataset.
GRANT USAGE ON SCHEMA platform_audit TO dp_datasets_admin;
ALTER DEFAULT PRIVILEGES FOR ROLE dp_gateway IN SCHEMA platform_audit GRANT SELECT, UPDATE, DELETE ON TABLES TO dp_datasets_admin;
