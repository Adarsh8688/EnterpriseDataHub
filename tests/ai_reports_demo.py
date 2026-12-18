"""Emit only reviewed fixtures for the post-dbt PostgreSQL CI check."""
from enterprise_datahub.sql_policy import _REPORTS, validate_report


def main() -> None:
    reports = {name: validate_report(sql).sql for name, sql in _REPORTS}
    print("BEGIN READ ONLY;")
    print("SET LOCAL ROLE hub_ai_reader;")
    print("SET LOCAL search_path = pg_catalog;")
    print("SET LOCAL statement_timeout = '3s';")
    for sql in reports.values():
        print(sql + ";")
    print(f"""
    DO $$
    BEGIN
        IF (SELECT revenue_eur FROM ({reports['total_revenue']}) r)
           IS DISTINCT FROM 24905.36 THEN
            RAISE EXCEPTION 'Unexpected demo sales total';
        END IF;
        IF (SELECT available_units FROM ({reports['stock_trend']}) t
            ORDER BY snapshot_date DESC LIMIT 1) IS DISTINCT FROM 2620 THEN
            RAISE EXCEPTION 'Unexpected demo closing inventory';
        END IF;
    END $$;
    COMMIT;
    """)


if __name__ == "__main__":
    main()
