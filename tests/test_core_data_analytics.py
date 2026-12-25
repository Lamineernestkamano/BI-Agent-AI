import unittest

import app.analyzer as legacy_analyzer
import app.chart_recommender as legacy_chart
import app.question_recommender as legacy_question
from biai_core.analytics import chart_recommender as core_chart
from biai_core.analytics import question_recommender as core_question
from biai_core.datasets import analyzer as core_analyzer

ANALYZER_FUNCTIONS = (
    "load_dataset", "analyze_dataframe", "analyze_file", "detect_outliers",
    "summarize_immediate_diagnostics", "detect_invalid_values", "detect_useless_columns",
    "detect_duplicates", "calculate_quality_score", "detect_numeric_text_columns",
    "fill_missing_values",
)


class TestCoreDataAnalytics(unittest.TestCase):
    def test_analyzer_wrapper_reexports_core(self):
        for name in ANALYZER_FUNCTIONS:
            self.assertIs(getattr(legacy_analyzer, name), getattr(core_analyzer, name))
        self.assertEqual(legacy_analyzer.SUPPORTED_FORMATS, core_analyzer.SUPPORTED_FORMATS)
        self.assertEqual(legacy_analyzer.MAX_FILE_SIZE, core_analyzer.MAX_FILE_SIZE)

    def test_chart_wrapper_reexports_core(self):
        self.assertIs(legacy_chart.recommend_charts, core_chart.recommend_charts)

    def test_question_wrapper_reexports_core(self):
        self.assertIs(legacy_question.recommend_questions, core_question.recommend_questions)
