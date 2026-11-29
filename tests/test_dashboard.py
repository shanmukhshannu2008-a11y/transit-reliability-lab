import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


PROJECT = Path(__file__).resolve().parents[1]


class DashboardTests(unittest.TestCase):
    def start_app(self):
        app = AppTest.from_file(
            str(PROJECT / "dashboard.py"),
            default_timeout=30,
        ).run()

        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.error), 0)
        return app

    def test_reviewed_report_loads(self):
        app = self.start_app()

        self.assertEqual(app.title[0].value, "Transit Reliability Lab")

        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(metrics["Validation days"], "12")
        self.assertEqual(metrics["Eligible examples"], "92,474")
        self.assertEqual(metrics["Lowest pooled error"], "2.695 min")

        comparison_tables = [
            element.value
            for element in app.dataframe
            if {"Model", "MAE (minutes)"}.issubset(element.value.columns)
        ]
        self.assertEqual(len(comparison_tables), 2)
        self.assertTrue(all(len(table) == 4 for table in comparison_tables))

    def test_final_test_results_displayed(self):
        app = self.start_app()

        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(metrics["Test examples"], "9,388")

        tables = [
            element.value
            for element in app.dataframe
            if "Test date" in element.value.columns
        ]
        self.assertEqual(len(tables), 1)
        table = tables[0]

        self.assertEqual(
            list(table["Test date"]),
            ["2025-12-06", "2025-12-07"],
        )
        self.assertEqual(list(table["Examples"]), [5421, 3967])
        self.assertAlmostEqual(
            table.iloc[0]["Model MAE (min)"], 3.0956, places=4
        )

        warnings = [element.value for element in app.warning]
        self.assertIn(
            "The model did not outperform persistence overall "
            "on the reserved historical test dates.",
            warnings,
        )

    def test_date_selection_updates_table(self):
        app = self.start_app()
        selector = next(
            element for element in app.selectbox
            if element.label == "Inspect a validation day"
        )
        selector.select("2025-12-05").run()

        self.assertEqual(len(app.exception), 0)

        # Identify the selected-day table by its columns and row order.
        tables = [
            element.value
            for element in app.dataframe
            if {"Model", "MAE (minutes)"}.issubset(element.value.columns)
        ]
        daily_tables = [
            table for table in tables
            if list(table["Model"]) == [
                "Persistence",
                "Recent trend",
                "Median-change model",
                "Decision tree",
            ]
        ]
        self.assertEqual(len(daily_tables), 1)
        table = daily_tables[0]
        scores = dict(zip(table["Model"], table["MAE (minutes)"]))

        self.assertAlmostEqual(scores["Persistence"], 2.482, places=3)
        self.assertAlmostEqual(scores["Decision tree"], 2.495, places=3)

    def test_empty_model_selection_is_handled(self):
        app = self.start_app()
        selector = next(
            element for element in app.multiselect
            if element.label == "Models to display"
        )
        selector.set_value([]).run()

        self.assertEqual(len(app.exception), 0)
        messages = [element.value for element in app.markdown]
        self.assertIn("Select at least one model to display.", messages)


if __name__ == "__main__":
    unittest.main()