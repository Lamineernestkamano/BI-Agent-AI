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
        for name, arguments in (
            ("dataset_profile", {}),
            ("missing_summary", {}),
            ("duplicate_summary", {}),
            ("numeric_summary", {"column": "value"}),
            ("categorical_summary", {"column": "category"}),
            ("correlation_summary", {"columns": ["value", "score"]}),
            ("chart_recommendations", {"columns": ["value", "category"]}),
            ("outliers", {"columns": ["value"]}),
            ("unused_columns", {}),
            ("aggregate", {"group_by": "category", "column": "value", "operation": "sum"}),
            ("filter", {"column": "category", "operator": "eq", "value": "b", "limit": 500}),
            ("descriptive_statistics", {"column": "score"}),
            ("normality_test", {"column": "score"}),
            ("safe_statistical_test", {"test": "correlation", "columns": ["value", "score"]}),
        ):
            json.dumps(self.tools.execute(name, arguments))

    def test_duplicate_summary_is_aggregate_only(self):
        df = pd.concat([pd.DataFrame({"category": ["x", "y", "z"]})] * 3, ignore_index=True)
        result = ExpertTools(df).execute("duplicate_summary", {})

        self.assertEqual(result["duplicate_row_count"], 9)
        self.assertEqual(result["duplicate_group_count"], 3)
        self.assertNotIn("rows", result)
        self.assertNotIn("sample", result)

    def test_duplicate_categories_are_bounded(self):
        df = pd.concat([pd.DataFrame({"category": [f"c{i}" for i in range(30)]})] * 2, ignore_index=True)
        tools = ExpertTools(df)

        categorical = tools.execute("categorical_summary", {"column": "category", "limit": 500})
        self.assertLessEqual(len(categorical["categories"]), 20)

    def test_dataset_profile_dtypes_are_bounded_with_truncation(self):
        df = pd.DataFrame({f"column_{index}": [index] for index in range(25)})

        profile = ExpertTools(df).execute("dataset_profile", {})

        self.assertLessEqual(len(profile["dtypes"]), 20)
        self.assertTrue(profile["dtypes_truncated"])

    def test_expert_id_enforces_registry_allowed_tools(self):
        tools = ExpertTools(self.df)

        profile = tools.execute("dataset_profile", {}, expert_id="data_analyst")
        self.assertEqual(profile["row_count"], 4)

        with self.assertRaises(ValueError):
            tools.execute("correlation_summary", {"columns": ["value", "score"]}, expert_id="data_analyst")
        with self.assertRaises(ValueError):
            tools.execute("dataset_profile", {}, expert_id="unknown_expert")

    def test_machine_learning_future_tools_are_not_required_by_execute(self):
        tools = ExpertTools(self.df)

        with self.assertRaises(ValueError):
            tools.execute("validate_supervised_task", {}, expert_id="machine_learning")

    def test_outliers_and_unused_columns_are_bounded_and_aggregate(self):
        df = pd.DataFrame({
            "normal": [1.0, 1.0, 1.0, 1.0, 100.0],
            "constant": [3.0] * 5,
            "missing": [None] * 5,
        })
        tools = ExpertTools(df)
        outliers = tools.execute("outliers", {"columns": ["normal"], "limit": 500})
        self.assertEqual(outliers["columns"]["normal"]["outlier_count"], 1)
        self.assertLessEqual(len(outliers["columns"]["normal"]["row_indices"]), 20)

        unused = tools.execute("unused_columns", {"limit": 500})
        names = {item["column"] for item in unused["columns"]}
        self.assertIn("constant", names)
        self.assertIn("missing", names)

    def test_analyst_aggregate_and_filter_are_bounded(self):
        df = pd.DataFrame({
            "region": ["north", "north", "south"],
            "sales": [10, 20, 30],
        })
        tools = ExpertTools(df)
        aggregate = tools.execute("aggregate", {"group_by": "region", "column": "sales", "operation": "sum"})
        self.assertEqual(aggregate["rows"][0]["region"], "north")
        self.assertEqual(aggregate["rows"][0]["value"], 30)

        filtered = tools.execute("filter", {"column": "region", "operator": "eq", "value": "north", "limit": 500})
        self.assertEqual(filtered["row_count"], 2)
        self.assertLessEqual(len(filtered["row_indices"]), 20)

    def test_safe_statistics_describe_and_check_normality(self):
        result = self.tools.execute("descriptive_statistics", {"columns": ["value", "score"]})
        self.assertIn("value", result["columns"])
        normality = self.tools.execute("normality_test", {"column": "score"})
        self.assertIn(normality["assessment"], ("normal", "not_normal", "insufficient_data"))

    def test_unknown_tool_and_column_are_rejected(self):
        with self.assertRaises(ValueError):
            self.tools.execute("drop_table", {})
        with self.assertRaises(ValueError):
            self.tools.execute("numeric_summary", {"column": "missing"})
        with self.assertRaises(ValueError):
            self.tools.execute("categorical_summary", {"column": "missing"})


if __name__ == "__main__":
    unittest.main()
