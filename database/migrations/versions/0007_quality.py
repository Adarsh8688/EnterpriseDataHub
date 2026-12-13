"""Versioned checks over immutable Bronze inputs."""
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE platform.quality_rules (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source_id bigint NOT NULL REFERENCES platform.data_sources,
            code text NOT NULL CHECK (btrim(code) <> ''),
            version integer NOT NULL CHECK (version > 0),
            severity text NOT NULL CHECK (severity IN ('warning','error','critical')),
            description text NOT NULL CHECK (btrim(description) <> ''),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (source_id, code, version)
        )
    """)
    op.execute("""
        INSERT INTO platform.quality_rules(source_id, code, version, severity, description)
        SELECT id, 'payload_object', 1, 'error', 'Bronze payload must be a JSON object'
        FROM platform.data_sources
        WHERE name IN ('erp_sales','warehouse_inventory','crm_customers')
    """)
    op.execute("""
        CREATE TABLE platform.quality_results (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            rule_id bigint NOT NULL REFERENCES platform.quality_rules,
            run_id bigint NOT NULL REFERENCES platform.pipeline_runs,
            batch_id bigint REFERENCES platform.ingestion_batches,
            page_id bigint REFERENCES bronze.crm_pages,
            checked_count bigint NOT NULL CHECK (checked_count >= 0),
            failed_count bigint NOT NULL CHECK (failed_count BETWEEN 0 AND checked_count),
            checked_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CHECK (num_nonnulls(batch_id, page_id) = 1),
            UNIQUE NULLS NOT DISTINCT (run_id, rule_id, batch_id, page_id)
        )
    """)
    op.execute("""
        CREATE INDEX quality_history ON platform.quality_results(rule_id, checked_at DESC)
    """)
    op.execute("""
        CREATE TABLE platform.quality_incidents (
            result_id bigint PRIMARY KEY REFERENCES platform.quality_results,
            opened_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            resolved_at timestamptz CHECK (resolved_at >= opened_at)
        )
    """)
    op.execute("""
        CREATE TABLE platform.quality_quarantine (
            result_id bigint NOT NULL REFERENCES platform.quality_incidents,
            record_key bigint NOT NULL CHECK (record_key > 0),
            quarantined_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            released_at timestamptz CHECK (released_at >= quarantined_at),
            PRIMARY KEY (result_id, record_key)
        )
    """)
    op.execute("""
        CREATE FUNCTION platform.check_quality_input() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT FROM platform.quality_rules q
                JOIN platform.pipeline_runs r ON r.source_id = q.source_id
                JOIN platform.data_sources s ON s.id = q.source_id
                WHERE q.id = NEW.rule_id AND r.id = NEW.run_id AND (
                    (s.kind IN ('csv','xlsx') AND EXISTS (
                        SELECT FROM platform.ingestion_batches b
                        WHERE b.id = NEW.batch_id AND b.source_id = s.id))
                    OR (s.name = 'crm_customers' AND EXISTS (
                        SELECT FROM bronze.crm_pages p
                        JOIN platform.pipeline_runs origin ON origin.id = p.run_id
                        WHERE p.id = NEW.page_id AND origin.source_id = s.id))
                )
            ) THEN
                RAISE EXCEPTION 'Quality input source mismatch' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER check_quality_input BEFORE INSERT OR UPDATE ON platform.quality_results
        FOR EACH ROW EXECUTE FUNCTION platform.check_quality_input()
    """)
    op.execute("""
        CREATE FUNCTION platform.check_failure() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        DECLARE
            evidence record;
        BEGIN
            SELECT s.name, r.batch_id, r.page_id INTO evidence
            FROM platform.quality_results r
            JOIN platform.quality_rules q ON q.id = r.rule_id
            JOIN platform.data_sources s ON s.id = q.source_id
            WHERE r.id = NEW.result_id AND r.failed_count > 0;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'Expected failed result' USING ERRCODE = '23514';
            END IF;
            IF TG_TABLE_NAME = 'quality_quarantine' THEN
                IF NOT EXISTS (
                    SELECT FROM bronze.sales_records
                    WHERE evidence.name = 'erp_sales' AND batch_id = evidence.batch_id
                    AND record_number = NEW.record_key
                    UNION ALL
                    SELECT FROM bronze.inventory_records
                    WHERE evidence.name = 'warehouse_inventory' AND batch_id = evidence.batch_id
                    AND record_number = NEW.record_key
                    UNION ALL
                    SELECT FROM bronze.crm_events
                    WHERE page_id = evidence.page_id AND event_id = NEW.record_key
                ) THEN
                    RAISE EXCEPTION 'Unknown Bronze record' USING ERRCODE = '23514';
                END IF;
            END IF;
            RETURN NEW;
        END
        $$
    """)
    for table in ("quality_incidents", "quality_quarantine"):
        op.execute(f"""
            CREATE TRIGGER check_failure BEFORE INSERT ON platform.{table}
            FOR EACH ROW EXECUTE FUNCTION platform.check_failure()
        """)
    op.execute("""
        CREATE VIEW platform.quality_scores AS
        SELECT r.id AS result_id, q.source_id, q.code, q.version, q.severity,
               r.run_id, r.batch_id, r.page_id, r.checked_at, r.checked_count, r.failed_count,
               round(100.0 * (r.checked_count - r.failed_count)
                     / nullif(r.checked_count, 0), 2) AS score_pct
        FROM platform.quality_results r JOIN platform.quality_rules q ON q.id = r.rule_id
    """)
    op.execute("GRANT SELECT ON platform.quality_rules, platform.quality_scores TO hub_ingest")
    op.execute("""
        GRANT SELECT, INSERT ON platform.quality_results, platform.quality_incidents,
        platform.quality_quarantine TO hub_ingest
    """)
    op.execute("GRANT UPDATE(resolved_at) ON platform.quality_incidents TO hub_ingest")
    op.execute("GRANT UPDATE(released_at) ON platform.quality_quarantine TO hub_ingest")


def downgrade() -> None:
    op.execute("DROP VIEW platform.quality_scores")
    op.execute("DROP TABLE platform.quality_quarantine, platform.quality_incidents")
    op.execute("DROP TABLE platform.quality_results, platform.quality_rules")
    op.execute("DROP FUNCTION platform.check_failure(), platform.check_quality_input()")
