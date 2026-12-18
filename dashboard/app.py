from datetime import date
from decimal import Decimal

import streamlit as st

from reporting import chart_spec, fetch, money, query

st.set_page_config(page_title="EnterpriseDataHub", layout="wide")
st.sidebar.title("EnterpriseDataHub")
page = st.sidebar.radio("Report", ["Executive overview", "Sales performance", "Inventory", "AI SQL Analyst"])
if page == "AI SQL Analyst":
    from chat import render_chat

    render_chat()
    st.stop()
start: date | None = st.sidebar.date_input("From", value=None, format="DD/MM/YYYY")
end: date | None = st.sidebar.date_input("Through", value=None, format="DD/MM/YYYY")
st.sidebar.button("Refresh data")
st.sidebar.caption("Dates are inclusive. Leave both blank for all available dates.")
st.title(page)
try:
    params = query(start, end)
except ValueError:
    st.warning("Choose an end date on or after the start date.")
    st.stop()

routes = {
    "Executive overview": ["sales", "inventory/trends"],
    "Sales performance": ["sales/regions", "sales/products"],
    "Inventory": ["inventory/warehouses", "inventory/trends"],
}
try:
    summary = fetch("summary", params)
    first, second = [fetch(route, params) for route in routes[page]]
except (OSError, ValueError):
    st.error("Reporting data unavailable. Check FastAPI and the Gold build, then refresh.")
    st.stop()


def metrics(values: dict[str, str | int]) -> None:
    widths = [1.65, 1, 1, 1.45] if "Revenue" in values else [1] * len(values)
    for col, (name, value) in zip(st.columns(widths), values.items(), strict=True):
        if isinstance(value, int):
            value = f"{value:,}"
        col.metric(name, value, border=True)


def chart(title: str, rows: list[dict], key: str, field: str, label: str) -> None:
    st.subheader(title)
    if not rows:
        st.info("No records in this period.")
        return
    records = [{key: row[key], field: float(row[field])} for row in rows]
    st.vega_lite_chart({"data": {"values": records}, **chart_spec(key, field, label)},
                       width="stretch")


sales = summary["sales"]
stock = summary["inventory"]
if page != "Inventory":
    metrics({"Revenue": money(sales["revenue_eur"]), "Invoices": sales["invoices"],
             "Units sold": sales["units_sold"], "Avg. invoice": money(sales["average_invoice_eur"])})
if page == "Sales performance":
    metrics({"Active customers": sales["active_customers"],
             "Avg. unit price": money(sales["average_unit_price_eur"])})
    left, right = st.columns(2)
    with left:
        chart("Revenue by region", first, "region", "revenue_eur", "Revenue (EUR)")
    with right:
        chart("Top products by revenue", second[:10], "product_id", "revenue_eur", "Revenue (EUR)")
else:
    if stock:
        st.caption(f"Inventory as of {stock['snapshot_date']}")
        pct = stock["availability_pct"]
        metrics({"On hand": stock["on_hand"], "Available": stock["available_units"],
                 "Reserved": stock["reserved"],
                 "Availability": "—" if pct is None else f"{Decimal(pct):.2f}%"})
    else:
        st.info("No inventory snapshot in this period.")
    left, right = st.columns(2)
    with left:
        if page == "Inventory":
            chart("Available by warehouse", first, "warehouse_name", "available_units", "Units")
        else:
            chart("Daily revenue", first, "invoice_date", "revenue_eur", "Revenue (EUR)")
    with right:
        chart("Available stock by snapshot", second, "snapshot_date", "available_units", "Units")
