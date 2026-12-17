# Phase 5.5 — Analytics API

The executive, sales and inventory pages can now be checked against one read-only
reporting interface. Run the application migration and dbt build before querying.
See /docs for the response schemas. All routes are GET under /analytics.

| Path | Grain |
|---|---|
| /summary | Period sales and latest inventory in one consistent database transaction |
| /sales | Invoice date |
| /sales/regions | Customer region |
| /sales/products | Product ID |
| /inventory | Latest snapshot in range |
| /inventory/warehouses | Warehouse at the same latest snapshot |
| /inventory/trends | One total per snapshot date |

Use inclusive ISO dates, for example /analytics/summary?start=2026-01-01&end=2026-01-02.
Omit either bound for an open interval. An empty period returns zero sales,
null averages, null current inventory and empty breakdowns. Percentages use
0–100 and are null for zero stock. Monetary amounts use decimal EUR.
Do not add invoice counts across products or stock across days.

Migration 0011 grants hub_status read access to four Gold tables. dbt repeats
these grants after replacement. Only aggregate outputs are exposed. Keep the
unauthenticated API local until the authentication milestone. Invalid ranges
return 422 and unavailable Gold relations return 503. During rollback restore
the previous dbt grants configuration together with the application version.

Run the regular Compose tests, then explicitly run tests/analytics_demo.py
after the synthetic dbt build. The second suite checks all seven endpoints.
Local Docker acceptance passed with 34 standard tests and 5 demo checks.
