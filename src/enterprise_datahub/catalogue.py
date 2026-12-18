"""Business metadata for the report selector. No queries or credentials in its JSON."""
import json
from dataclasses import asdict, dataclass

from enterprise_datahub.sql_policy import MAX_ROWS, QueryRejected, Report, report_by_name


@dataclass(frozen=True, slots=True)
class Field:
    name: str
    meaning: str
    unit: str


@dataclass(frozen=True, slots=True)
class ReportSpec:
    name: str
    source: str
    grain: str
    fields: tuple[Field, ...]
    question: str
    rule: str


REVENUE = Field("revenue_eur", "Sales revenue", "EUR")
REGION = Field("region", "Customer sales region", "category")
DATE = Field("snapshot_date", "Inventory observation date", "date")
AVAILABLE = Field("available_units", "On hand less reserved", "units")
SALES = "gold.monthly_sales"
STOCK = "gold.daily_stock"

CATALOGUE = (
    ReportSpec("total_revenue", SALES, "All recorded sales", (REVENUE,),
               "What is total revenue?", "Covers all months. A null result means no recorded sales."),
    ReportSpec("regional_revenue", SALES, "One row per region", (REGION, REVENUE),
               "Which region has the highest revenue?",
               "Revenue spans all months. A limited ranking may omit regions tied for first."),
    ReportSpec("monthly_sales", SALES, "One row per calendar month and region",
               (Field("month_start", "First day identifying the reporting month", "date"),
                REGION, Field("invoices", "Distinct invoices in this group", "invoices"),
                Field("units_sold", "Sales quantity", "units"), REVENUE),
               "What were monthly sales by region?",
               "Month start does not represent daily sales. Do not sum distinct invoice counts across groups."),
    ReportSpec("warehouse_stock", STOCK, "One row per snapshot date and warehouse",
               (DATE, Field("warehouse_name", "Warehouse display name", "category"),
                Field("on_hand", "Physical stock including reservations", "units"),
                Field("reserved", "Stock allocated to orders", "units"), AVAILABLE,
                Field("out_of_stock_products", "Products with zero available units", "products")),
               "How much stock was reserved at each warehouse on each date?",
               "Newest dates first. Never sum across dates. A row limit can split one snapshot."),
    ReportSpec("stock_trend", STOCK, "One row per observed date across all warehouses",
               (DATE, AVAILABLE), "How did available inventory change?",
               "Newest dates first. Use the first row for current stock. Missing dates do not imply zero."),
)


def resolve(name: str, limit: int = MAX_ROWS) -> Report:
    """Reject identifiers outside the intersection of catalogue and policy."""
    if not isinstance(name, str) or not any(item.name == name for item in CATALOGUE):
        raise QueryRejected("Unknown report")
    return report_by_name(name, limit)


def catalogue_json() -> str:
    return json.dumps({"max_rows": MAX_ROWS, "reports": [asdict(item) for item in CATALOGUE]},
                      indent=2, ensure_ascii=False)


if __name__ == "__main__":
    print(catalogue_json())
