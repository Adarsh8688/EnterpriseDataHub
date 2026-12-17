# Phase 5.6 — Streamlit reporting

Use compose.streamlit.yaml alongside docker-compose.yml and compose.powerbi.yaml.
Build and start dashboard after the demo dbt build. Open http://127.0.0.1:18501.
The optional HUB_DASHBOARD_PORT changes only the host port. No DB credentials
are supplied to the dashboard. Keep it local until authentication is available.

Executive overview combines period revenue with the latest stock in range.
Sales performance ranks products by revenue. Inventory compares warehouses
on the same snapshot. Charts and summary use separate API calls. Refresh
after a warehouse rebuild. Empty dates include all history.

Run python -m unittest -v test_reporting in the dashboard container to check
formatting, date validation and all three pages against the demo API.

For acceptance, leave dates blank and check total revenue of EUR 24,905.36.
Set Through to 1 January 2026 on Inventory and verify 3,446 available units.
Clear the date to restore the 2 January snapshot of 2,620 units. Date labels
show observed days with equal spacing. Missing days are not zero stock.
The foundation workflow runs the dashboard checks after the demo dbt build.
