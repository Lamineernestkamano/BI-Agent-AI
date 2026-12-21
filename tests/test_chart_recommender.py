import unittest

import pandas as pd

from app.chart_recommender import recommend_charts


class TestChartRecommender(unittest.TestCase):

    def test_one_numeric_column_recommends_histogram(self):
        recommendations = recommend_charts(pd.DataFrame({"value": [1, 2, 3]}))

        self.assertEqual(recommendations[0]["chart_type"], "histogram")

    def test_low_cardinality_category_recommends_bar(self):
        df = pd.DataFrame({"status": ["open"] * 50 + ["closed"] * 50})

        recommendations = recommend_charts(df)

        self.assertIn("bar", [item["chart_type"] for item in recommendations])

    def test_high_cardinality_category_recommends_top10(self):
        df = pd.DataFrame({"id": [f"id-{index}" for index in range(100)]})

        recommendations = recommend_charts(df)

        self.assertIn("bar_top10", [item["chart_type"] for item in recommendations])

    def test_no_chartable_columns_returns_empty(self):
        recommendations = recommend_charts(
            pd.DataFrame({"text": [""] * 3, "flag": [None] * 3})
        )

        self.assertEqual(recommendations, [])

    def test_date_and_numeric_recommends_timeline(self):
        df = pd.DataFrame({
            "date": ["2026-01-01", "2026-01-02", "2026-01-03"],
            "sales": [10, 20, 30],
        })

        recommendations = recommend_charts(df)

        self.assertIn("timeline", [item["chart_type"] for item in recommendations])


if __name__ == "__main__":
    unittest.main()
