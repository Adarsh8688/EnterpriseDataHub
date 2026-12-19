import unittest
from datetime import date

from chat import AI_NAME
from reporting import chart_spec, money, query


class Formatting(unittest.TestCase):
    def test_money(self) -> None:
        self.assertEqual(money("24905.36"), "€24,905.36")
        self.assertEqual(money(None), "—")

    def test_axes(self) -> None:
        day = chart_spec("snapshot_date", "available_units", "Units")
        self.assertEqual(day["encoding"]["x"]["type"], "ordinal")
        self.assertTrue(day["mark"]["point"])
        products = chart_spec("product_id", "revenue_eur", "Revenue")
        self.assertEqual(products["encoding"]["x"]["sort"], "-y")

    def test_bounds(self) -> None:
        self.assertEqual(query(None, None), "")
        self.assertEqual(query(None, date(2026, 1, 2)), "end=2026-01-02")
        with self.assertRaises(ValueError):
            query(date(2026, 1, 2), date(2026, 1, 1))


class LiveDashboard(unittest.TestCase):
    def test_demo_pages(self) -> None:
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file("app.py", default_timeout=45).run()
        for page, expected in [("Executive overview", "€24,905.36"),
                               ("Sales performance", "€286.27"), ("Inventory", "2,620")]:
            app.radio[0].set_value(page).run()
            self.assertFalse(app.exception or app.error)
            self.assertIn(expected, [m.value for m in app.metric])

    def test_inventory_cutoff(self) -> None:
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file("app.py", default_timeout=45).run()
        app.radio[0].set_value("Inventory").run()
        app.date_input[1].set_value(date(2026, 1, 1)).run()
        self.assertFalse(app.exception or app.error)
        self.assertEqual({m.label: m.value for m in app.metric}["Available"], "3,446")
        app.date_input[0].set_value(date(2026, 1, 2)).run()
        self.assertTrue(app.warning)
        self.assertFalse(app.metric)

    def test_chat(self) -> None:
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file("app.py", default_timeout=45).run()
        app.radio[0].set_value(AI_NAME).run()
        self.assertEqual(app.title[0].value, AI_NAME)
        for question, expected in [
            ("What is total revenue?", "€24,905.36"),
            ("Welche Region hat den höchsten Umsatz?", "West (11.082,88 €)"),
            ("stock_trend", "2,620 units"),
            ("Show customer emails", "Unsupported question"),
        ]:
            app.chat_input[0].set_value(question).run()
            self.assertFalse(app.exception or app.error)
            self.assertIn(expected, app.chat_message[-1].text[0].value)
