# Phase 6.1 — Analyst access

The future analyst can report monthly sales by region and daily stock by
warehouse. The two existing dbt marts exclude invoice lines, individual
customers, raw payloads and quarantine records. Product rankings are outside
this scope. Never sum stock over dates or assume a month is a single day.

Migration 0012 creates a non-login group. No application is assigned the
group yet. Existing marts receive SELECT immediately. Fresh installations
get the grants on dbt build. Run scripts/verify_ai.sql as the migration
administrator after materialization. It switches role for one read-only
transaction and checks effective access, including column grants.

The group alone is not a SQL sandbox. Before connecting any model, enforce
an allowlist of relations, columns and operations, bounded results and a
statement timeout. Use a separate restricted runtime identity. Never give
the model administrative database credentials.

For rollback restore the prior dbt configuration and application alongside
the downgrade to 0011. No business tables are dropped by this migration.
