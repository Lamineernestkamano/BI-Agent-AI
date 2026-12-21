import unittest

import pandas as pd

from app.analyzer import summarize_immediate_diagnostics


class TestImmediateDiagnostics(unittest.TestCase):

    def test_summarizes_missing_duplicates_and_outliers(self):
        df = pd.DataFrame({
            "value": [1, 1, 1, 100],
            "category": ["a", "a", "b", None],
        })

        result = summarize_immediate_diagnostics(df)

        self.assertEqual(result["missing_count"], 1)
        self.assertEqual(result["duplicate_count"], 1)
        self.assertEqual(result["outlier_count"], 1)

    def test_non_numeric_dataset_has_no_outliers(self):
        df = pd.DataFrame({"category": ["a", "b", "c"]})

        result = summarize_immediate_diagnostics(df)

        self.assertEqual(result["outlier_count"], 0)


if __name__ == "__main__":
    unittest.main()
