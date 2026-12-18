"""Offline nearest-example classification with conservative scope checks."""
from collections import Counter
from math import log, sqrt
from unicodedata import normalize

from enterprise_datahub.catalogue import CATALOGUE

# German examples also serve as integration fixtures for each approved report.
GERMAN = {
    "total_revenue": "Wie hoch ist unser Gesamtumsatz?",
    "regional_revenue": "Welche Region hat den höchsten Umsatz?",
    "monthly_sales": "Zeige mir den monatlichen Umsatz nach Region.",
    "warehouse_stock": "Zeige den Bestand pro Lager.",
    "stock_trend": "Wie hat sich der verfügbare Bestand entwickelt?",
}

_EXAMPLES = {
    "total_revenue": (
        "What is our total revenue?", "Show me total sales revenue", "How much money did we make?",
        "How much revenue did we generate?", "Gesamtumsatz", "Wie viel Umsatz haben wir insgesamt erzielt?",
    ),
    "regional_revenue": (
        "Revenue by region", "Rank regions by revenue", "Which region generated the most revenue?",
        "Welche Region hat den meisten Umsatz?", "Umsatz nach Region", "Welche Region erzielt den meisten Umsatz?",
    ),
    "monthly_sales": (
        "Monthly revenue by region", "Sales by month and region", "Monthly sales by region",
        "Monatlicher Umsatz nach Region", "Umsatz nach Monat und Region",
    ),
    "warehouse_stock": (
        "Available inventory by warehouse", "Stock by warehouse", "Reserved stock per warehouse",
        "How much available stock does each warehouse have?", "Verfügbarer Bestand je Lager",
        "Reservierten Bestand pro Lager", "Reservierter Bestand pro Lager", "Lagerbestand nach Lager",
    ),
    "stock_trend": (
        "Available stock over time", "Available inventory trend", "Daily available stock",
        "How has available stock changed?", "Verlauf des verfügbaren Bestands",
        "Verfügbarer Bestand im Zeitverlauf", "Täglicher verfügbarer Bestand",
    ),
}

_FILLER = frozenset("""
    please show me tell give us the our what is are was were how much did we do does have
    can could you bitte zeig zeige mir uns den die das der des unser unsere ist wie
    hoch viel haben wir hat sich
""".split())


def _clean(text: str) -> str:
    text = " ".join(normalize("NFC", text).casefold().split())
    return text.removesuffix("?").removesuffix(".").strip()


def _tokens(text: str) -> frozenset[str]:
    return frozenset(_clean(text).split()) - _FILLER


_DOCS = tuple(
    (spec.name, _tokens(example))
    for spec in CATALOGUE
    for example in (spec.question, GERMAN[spec.name], *_EXAMPLES[spec.name])
)
_DF = Counter(token for _, words in _DOCS for token in words)
# Squared IDF weights for cosine similarity with binary term frequencies.
_WEIGHT = {term: (1 + log((1 + len(_DOCS)) / (1 + count))) ** 2 for term, count in _DF.items()}


def _weight(words: frozenset[str]) -> float:
    return sum(_WEIGHT[word] for word in sorted(words))


# Match whole phrases after removing only the existing conversational fillers.
# Keep these outside the similarity index so other scores stay unchanged.
_PARAPHRASES = {
    "earn in total sales": "total_revenue",
    "war umsatz insgesamt": "total_revenue",
    "rank regions by sales revenue": "regional_revenue",
    "welche region führt beim umsatz": "regional_revenue",
    "break down regional revenue by month": "monthly_sales",
    "umsatz je monat und region": "monthly_sales",
    "available stock per warehouse": "warehouse_stock",
    "bestand jedes lager": "warehouse_stock",
    "available inventory over time": "stock_trend",
    "verändert verfügbare bestand": "stock_trend",
}


def select_intent(question: str) -> str | None:
    """Return one catalogue key or abstain. Never pass SQL to the planner."""
    text = _clean(question)
    for spec in CATALOGUE:
        if text in (spec.name, _clean(spec.question)):
            return spec.name
    phrase = " ".join(word for word in text.split() if word not in _FILLER)
    if phrase in _PARAPHRASES:
        return _PARAPHRASES[phrase]
    words = _tokens(text)
    if not words or not words.issubset(_WEIGHT):
        return None
    # Do not infer a time series from a regional ranking, or vice versa.
    if words & {"region", "regions"} and not words & {"revenue", "sales", "umsatz"}:
        return None
    scores: dict[str, float] = {}
    for name, example in _DOCS:
        # Never discard a qualifier just because a shorter example matches.
        if name == "monthly_sales" and not words & {"month", "monthly", "monat", "monatlicher", "monatlichen"}:
            continue
        if name == "stock_trend" and not words & {"available", "verfügbare", "verfügbarer", "verfügbaren"}:
            continue
        if not words.issubset(example):
            continue
        score = sqrt(_weight(words) / _weight(example))
        scores[name] = max(score, scores.get(name, 0.0))
    ranked = sorted(scores.items(), key=lambda pair: pair[1], reverse=True)
    if not ranked or ranked[0][1] < 0.87:
        return None
    if len(ranked) > 1 and ranked[0][1] - ranked[1][1] < 0.08:
        return None
    return ranked[0][0]
