-- Control database (dataplatform_control): exactly what the Gateway login dp_gateway reads and writes. Rules as data: a new Gateway table is one more name below.
-- Run as the database OWNER (dp_control) AFTER cdm-api applied its migrations. Dev: compose service db-grants, before the gateway starts.
-- Cluster: one-off after the first cdm-api start and after a release that adds a table here (docs/deploy-kubernetes.md). Idempotent; a missing table fails loudly.
\set ON_ERROR_STOP on
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', current_database()) \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO dp_gateway', current_database()) \gexec
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA platform TO dp_gateway;

-- Registry read side (EfRegisteredPackageReader), access snapshot (EfKeySnapshotSource), quota (NpgsqlUsageTotalsSource), data version (PlatformRunsDatasetVersionSource).
GRANT SELECT ON
  platform.packages, platform.package_versions, platform.registration_attempts, platform.package_classes, platform.package_tools, platform.package_ui_files,
  platform.api_keys, platform.tenants, platform.plans, platform.plan_tool_weights, platform.grants,
  platform.usage_hourly, platform.runs
  TO dp_gateway;
-- Usage meter (NpgsqlUsageSink): insert only; partitions are created ahead by cdm-api.
GRANT INSERT ON platform.usage_calls TO dp_gateway;
-- Query-embedding cache and ledger (NpgsqlEmbedCache, NpgsqlEmbedLedger): upserts.
GRANT SELECT, INSERT, UPDATE ON platform.embed_cache, platform.embed_ledger TO dp_gateway;
-- Last-used stamp of API keys (NpgsqlLastUsedStore): one column.
GRANT UPDATE (last_used_at) ON platform.api_keys TO dp_gateway;
-- Webhook feed watch (NpgsqlWebhookFeedStore): which feeds are subscribed (no URL, no secret), and the feed heads it keeps.
GRANT SELECT (id, enabled) ON platform.webhook_subscriptions TO dp_gateway;
GRANT SELECT (subscription_id, dataset, tool) ON platform.webhook_subscription_feeds TO dp_gateway;
GRANT SELECT, INSERT, UPDATE ON platform.webhook_feeds TO dp_gateway;
