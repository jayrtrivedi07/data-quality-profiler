import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import profiler  # noqa: E402


class ProfilerTests(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame({
            "id": [1, 2, 3, 4, 5],
            "amount": [10, 12, 11, 13, 500],
            "amount_text": ["1,200", "900", "450", "1,050", "700"],
            "region": ["West", None, None, "North", "West"],
            "country": ["IN"] * 5,
        })
        self.summary = profiler.profile_dataframe(self.df)
        self.cols = {c.name: c for c in self.summary["column_profiles"]}

    def test_counts(self):
        self.assertEqual(self.summary["rows"], 5)
        self.assertEqual(self.summary["columns"], 5)
        self.assertEqual(self.summary["duplicates"], 0)

    def test_outlier_detected(self):
        self.assertEqual(self.cols["amount"].outliers, 1)

    def test_numbers_stored_as_text(self):
        self.assertIn("Numbers stored as text", self.cols["amount_text"].warnings)

    def test_high_nulls(self):
        self.assertEqual(self.cols["region"].null_pct, 40.0)
        self.assertTrue(any(w.startswith("High nulls") for w in self.cols["region"].warnings))

    def test_constant_and_id_columns(self):
        self.assertIn("Constant column (one value)", self.cols["country"].warnings)
        self.assertIn("Unique per row (possible ID / key)", self.cols["id"].warnings)

    def test_duplicates(self):
        df = pd.concat([self.df, self.df.iloc[[0]]], ignore_index=True)
        self.assertEqual(profiler.profile_dataframe(df)["duplicates"], 1)

    def test_html_report(self):
        report = profiler.render_html(self.summary, "test.csv")
        self.assertIn("Data Quality Report", report)
        self.assertIn("amount_text", report)


if __name__ == "__main__":
    unittest.main()
