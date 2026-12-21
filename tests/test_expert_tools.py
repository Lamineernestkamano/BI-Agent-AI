import json
import unittest

import pandas as pd

from app.expert_tools import ExpertTools


class TestExpertTools(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame(
            {
                "value": [1.0, 2.0, None, 4.0],
                "score": [10.0, 12.0, 11.0, 14.0],
                "category": ["a", "b", "b", "c"],
            }
        )
        self.tools = ExpertTools(self.df)

    def test_tools_are_json_serializable(self):
        for name in (
            "dataset_profile",
            "missing_summary",
            "duplicate_summary",
            "numeric_summary",
            "categorical_summary",
            "correlation_summary",
            "chart_recommendations",
        ):
            arguments = {}
            if name in ("numeric_summary", "categorical_summary"):
                arguments["column"] = "value" if name == "numeric_summary" else "category"
            if name == "correlation_summary":
                arguments["columns"] = ["value", "score"]
            if name == "chart_recommendations":
                arguments["columns"] = ["value", "category"]
            json.dumps(self.tools.execute(name, arguments))

    def test_unknown_tool_and_column_are_rejected(self):
        with self.assertRaises(ValueError):
            self.tools.execute("drop_table", {})
        with self.assertRaises(ValueError):
            self.tools.execute("numeric_summary", {"column": "missing"})
        with self.assertRaises(ValueError):
            self.tools.execute("categorical_summary", {"column": "missing"})

    def test_duplicate_rows_and_categories_are_bounded(self):
        df = pd.concat([pd.DataFrame({"category": [f"c{i}" for i in range(30)]})] * 2, ignore_index=True)
        tools = ExpertTools(df)

        categorical = tools.execute("categorical_summary", {"column": "category", "limit": 500})
        self.assertLessEqual(len(categorical["categories"]), 20)

        duplicate = tools.execute("duplicate_summary", {"limit": 500})
        self.assertLessEqual(len(duplicate["rows"]), 20)


if __name__ == "__main__":
    unittest.main()
