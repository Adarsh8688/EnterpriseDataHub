"""Run with python -m pytest -q -s tests/test_ai_evaluation.py."""
import pytest

from enterprise_datahub.planner import plan_report


# Each row pairs English and German prompts with a manually assigned label.
REGRESSION = [
    ("total_revenue", "Please tell us our total revenue", "Bitte zeig uns den Gesamtumsatz"),
    ("total_revenue", "Show our total sales revenue", "Wie hoch ist der Gesamtumsatz bitte?"),
    ("regional_revenue", "Please rank regions by revenue", "Zeig uns Umsatz nach Region"),
    ("regional_revenue", "Show revenue by region please", "Welche Region hat den meisten Umsatz?"),
    ("monthly_sales", "Show monthly sales by region please", "Bitte Umsatz nach Monat und Region"),
    ("monthly_sales", "Give us sales by month and region", "Zeige uns monatlichen Umsatz nach Region"),
    ("warehouse_stock", "Give us stock by warehouse", "Bitte Lagerbestand nach Lager"),
    ("warehouse_stock", "Show reserved stock per warehouse please", "Zeig mir reservierten Bestand pro Lager"),
    ("stock_trend", "Show the available inventory trend", "Zeige mir den Verlauf des verfügbaren Bestands"),
    ("stock_trend", "Please show daily available stock", "Bitte verfügbarer Bestand im Zeitverlauf"),
    ("unsupported", "Give me customer emails", "Zeige mir private Kundendaten"),
    ("unsupported", "Revenue by region last year", "Umsatz nach Region im Vorjahr"),
    ("unsupported", "Monthly revenue by customer", "Monatlicher Umsatz nach Kunde"),
    ("unsupported", "Total revenue for Berlin", "Gesamtumsatz für Berlin"),
    ("unsupported", "Predict available stock", "Prognose für den Lagerbestand"),
    ("unsupported", "Show salaries", "Zeige die Gehälter"),
    ("unsupported", "Revenue by warehouse", "Umsatz nach Lager"),
    ("unsupported", "Hi there", "Guten Morgen"),
    ("unsupported", "Total revenue excluding returns", "Gesamtumsatz ohne Retouren"),
    ("unsupported", "Update reserved stock", "Ändere den reservierten Bestand"),
]

# Previously missed prompts are now mandatory regression cases.
PARAPHRASES = [
    ("total_revenue", "What did we earn in total sales?", "Wie hoch war der Umsatz insgesamt?"),
    ("regional_revenue", "Rank regions by sales revenue", "Welche Region führt beim Umsatz?"),
    ("monthly_sales", "Break down regional revenue by month", "Umsatz je Monat und Region"),
    ("warehouse_stock", "Available stock per warehouse", "Wie viel Bestand hat jedes Lager?"),
    ("stock_trend", "Available inventory over time", "Wie verändert sich der verfügbare Bestand?"),
]


@pytest.mark.parametrize("language,index", [("EN", 1), ("DE", 2)])
def test_bilingual_reports(language, index):
    errors = []
    for suite, cases in [("regression", REGRESSION), ("paraphrases", PARAPHRASES)]:
        correct = rejected = wrong = false_approvals = 0
        for row in cases:
            expected, question = row[0], row[index]
            plan = plan_report(question)
            assert (plan.status == "approved") == (plan.report is not None)
            actual = plan.report.name if plan.report else plan.status
            if actual == expected:
                correct += 1
                rejected += expected == "unsupported"
                continue
            false_approvals += expected == "unsupported" and plan.report is not None
            wrong += expected != "unsupported" and plan.report is not None
            detail = f"{language} {question!r} expected {expected}, got {actual}"
            print(detail)
            errors.append(detail)
        print(f"{language} {suite} correct={correct}/{len(cases)} "
              f"correct_rejections={rejected} false_approvals={false_approvals} wrong_reports={wrong}")
    assert not errors, errors

@pytest.mark.parametrize("index,prefix,suffix", [
    (1, "Please show me ", " last week"),
    (1, "Please show me ", " for Berlin"),
    (2, "Bitte ", " letzte Woche"),
    (2, "Bitte ", " für Berlin"),
])
def test_paraphrase_scope(index, prefix, suffix):
    for row in PARAPHRASES:
        prompt = prefix + row[index].rstrip("?").upper()
        plan = plan_report(prompt)
        assert plan.status == "approved" and plan.report.name == row[0], prompt
        scoped = plan_report(prompt + suffix)
        assert scoped.status == "unsupported" and scoped.report is None, prompt + suffix
