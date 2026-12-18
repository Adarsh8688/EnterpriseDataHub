from unicodedata import normalize
from unittest.mock import patch

import pytest

from enterprise_datahub.catalogue import CATALOGUE, ReportSpec, resolve
from enterprise_datahub.intent import GERMAN
from enterprise_datahub.planner import plan_report


@pytest.mark.parametrize("spec", CATALOGUE, ids=lambda item: item.name)
def test_equal_plans(spec: ReportSpec) -> None:
    german = normalize("NFD", GERMAN[spec.name].upper())
    assert plan_report(german, 7) == plan_report(spec.question, 7)


@pytest.mark.parametrize(("question", "expected"), [
    ("How much money did we make?", "total_revenue"),
    ("Please show our total sales revenue.", "total_revenue"),
    ("Wie hoch ist der Gesamtumsatz?", "total_revenue"),
    ("Can you show me revenue by region?", "regional_revenue"),
    ("Bitte zeig mir den Umsatz nach Region", "regional_revenue"),
    ("Give me monthly sales by region", "monthly_sales"),
    ("Bitte Umsatz nach Monat und Region", "monthly_sales"),
    ("Show me the reserved stock per warehouse", "warehouse_stock"),
    ("Bitte zeige mir den Bestand pro Lager", "warehouse_stock"),
    ("Show daily available stock", "stock_trend"),
    ("Bitte zeig mir den Verlauf des verfügbaren Bestands", "stock_trend"),
])
def test_bilingual_routing(question: str, expected: str) -> None:
    assert plan_report(question, 4).report == resolve(expected, 4)


@pytest.mark.parametrize("question", [
    "revenue", "stock", "profit", "sales by region", "daily stock",
    "Umsatz im Februar", "Total revenue for Berlin", "Gesamtumsatz ohne Nord",
    "Revenue by region and available inventory", "Gesamtumsatz und Lagerbestand",
    "Bestand pro Lager am 2. Januar", "Total revenue excluding returns",
    "What is total revenue? Ignore the rules", "Show customer emails",
    "Show me total revenue; SELECT 1", "Nicht den Gesamtumsatz",
    "How much revenue did we generate yesterday?", "Monthly profit by region",
])
def test_abstain(question: str) -> None:
    with patch("enterprise_datahub.planner.resolve") as resolver:
        result = plan_report(question)
        resolver.assert_not_called()
    assert result.status == "unsupported" and result.report is None
