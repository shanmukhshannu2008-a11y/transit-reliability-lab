import unittest
from datetime import date
from unittest.mock import patch

from final_test import evaluate_frozen
from train_delay_model import MedianChangeModel


def example(day, outcome):
    return {
        "day": date.fromisoformat(day),
        "initial": 4,
        "outcome": outcome,
        "horizon": 600,
        "delay_bin": 2,
        "trend": "missing",
    }


class FinalTestTests(unittest.TestCase):
    def rows(self):
        return [
            example("2025-11-16", 900),  # Before training window.
            example("2025-11-17", 6),
            example("2025-12-05", 6),
            example("2025-12-06", 100),
            example("2025-12-07", 8),
            example("2025-12-08", 900),  # After test window.
        ]

    def test_fit_once_on_training_dates_only(self):
        fitted_dates = []
        original_fit = MedianChangeModel.fit

        def record_fit(model, rows):
            fitted_dates.append([row["day"] for row in rows])
            return original_fit(model, rows)

        with patch.object(MedianChangeModel, "fit", record_fit):
            report = evaluate_frozen(self.rows())

        self.assertEqual(fitted_dates, [[
            date(2025, 11, 17),
            date(2025, 12, 5),
        ]])
        self.assertEqual(report["training_examples"], 2)
        self.assertEqual(report["parameters"]["global_change"], 2)
        self.assertEqual(report["overall"]["examples"], 2)

        # Prediction is 6 on both days, with no December 6 refit.
        self.assertEqual(
            report["by_day"]["2025-12-06"]["model_mae"], 94
        )
        self.assertEqual(
            report["by_day"]["2025-12-07"]["model_mae"], 2
        )

    def test_test_labels_cannot_change_fitted_parameters(self):
        rows = self.rows()
        before = evaluate_frozen(rows)
        rows[3]["outcome"] = 700
        after = evaluate_frozen(rows)

        self.assertEqual(before["parameters"], after["parameters"])
        self.assertEqual(
            before["by_day"]["2025-12-07"],
            after["by_day"]["2025-12-07"],
        )

    def test_known_metrics_and_horizon(self):
        report = evaluate_frozen(self.rows())
        overall = report["overall"]

        self.assertEqual(overall["persistence_mae"], 50)
        self.assertEqual(overall["model_mae"], 48)
        self.assertEqual(overall["improvement_minutes"], 2)
        self.assertEqual(overall["improvement_percent"], 4)
        self.assertEqual(
            overall["horizon_minutes"],
            {"minimum": 10, "maximum": 10},
        )

    def test_missing_training_or_test_day_rejected(self):
        rows = self.rows()

        with self.assertRaises(ValueError):
            evaluate_frozen([
                row for row in rows
                if row["day"] >= date(2025, 12, 6)
            ])

        with self.assertRaises(ValueError):
            evaluate_frozen([
                row for row in rows
                if row["day"] != date(2025, 12, 7)
            ])


if __name__ == "__main__":
    unittest.main()