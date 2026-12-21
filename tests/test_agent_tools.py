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


if __name__ == "__main__":
    unittest.main()
