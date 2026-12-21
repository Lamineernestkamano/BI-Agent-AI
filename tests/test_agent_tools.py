import json
import unittest

import pandas as pd

from app.agent_tools import ToolRegistry


class TestAgentTools(unittest.TestCase):

    def setUp(self):
        self.df = pd.DataFrame({
            "value": [1, 2, 2, 100],
            "category": ["a", "b", "b", "c"],
        })
        self.registry = ToolRegistry(self.df)

    def test_allowed_tools_and_json_serializable_results(self):
        result = self.registry.execute("dataset_summary", {})

        self.assertEqual(result["total_rows"], 4)
        json.dumps(result)

    def test_unknown_tool_is_rejected(self):
        with self.assertRaises(ValueError):
            self.registry.execute("delete_data", {})

    def test_unknown_column_is_rejected(self):
        with self.assertRaises(ValueError):
            self.registry.execute("numeric_statistics", {"column": "missing"})

    def test_unknown_arguments_are_rejected(self):
        with self.assertRaises(ValueError):
            self.registry.execute("dataset_summary", {"unexpected": True})

    def test_preview_is_bounded(self):
        df = pd.DataFrame({"value": range(100)})
        registry = ToolRegistry(df)

        result = registry.execute("preview", {"limit": 500})

        self.assertLessEqual(len(result["rows"]), 20)

    def test_non_numeric_outliers_is_empty(self):
        registry = ToolRegistry(pd.DataFrame({"category": ["a", "b"]}))

        result = registry.execute("outliers", {})

        self.assertEqual(result["outliers"], [])

    def test_outlier_preview_is_bounded(self):
        df = pd.DataFrame({"value": [1] * 50 + [100] * 30})
        result = ToolRegistry(df).execute("outliers", {})

        for detail in result["outliers"]:
            self.assertLessEqual(len(detail["outlier_values"]), 20)

    def test_categorical_summary_uses_full_column_counts(self):
        df = pd.DataFrame({
            "id_transaction": ["T0"] * 45 + ["T1"] * 40 + ["T2"] * 35,
        })
        registry = ToolRegistry(df)

        result = registry.execute("categorical_summary", {
            "column": "id_transaction",
        })

        self.assertEqual(result["column"], "id_transaction")
        self.assertEqual(result["unique_count"], 3)
        self.assertEqual(result["most_frequent"], {"value": "T0", "count": 45})
        self.assertEqual(result["categories"][0], {"value": "T0", "count": 45})
        self.assertFalse(result["truncated"])
        json.dumps(result)

    def test_categorical_summary_is_bounded_and_validated(self):
        df = pd.DataFrame({
            "category": [f"c{index}" for index in range(30)],
            "other": ["x"] * 30,
        })
        registry = ToolRegistry(df)

        limited = registry.execute("categorical_summary", {
            "column": "category",
            "limit": 5,
        })
        capped = registry.execute("categorical_summary", {
            "column": "category",
            "limit": 500,
        })
        all_columns = registry.execute("categorical_summary", {})

        self.assertEqual(len(limited["categories"]), 5)
        self.assertTrue(limited["truncated"])
        self.assertEqual(limited["unique_count"], 30)
        self.assertEqual(len(capped["categories"]), 20)
        self.assertIn("category", all_columns["columns"])
        with self.assertRaises(ValueError):
            registry.execute("categorical_summary", {"column": "missing"})
        for bad_limit in (True, "5", 0, -1):
            with self.subTest(limit=bad_limit):
                with self.assertRaises(ValueError):
                    registry.execute("categorical_summary", {
                        "column": "category",
                        "limit": bad_limit,
                    })


if __name__ == "__main__":
    unittest.main()
