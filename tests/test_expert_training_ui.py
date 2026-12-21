import unittest
from unittest.mock import patch

import pandas as pd

from app.agent import AgentResult
from app.views import (
    build_expert_exchange,
    confirm_and_train_model,
    format_expert_result,
    format_ml_result,
    ml_model_options,
)


def make_classification_df():
    df = pd.DataFrame({
        "group": ["a", "b"] * 50,
        "value": list(range(100)),
        "target": [0, 1] * 50,
    })
    df["target_copy"] = df["target"]
    return df


def make_regression_df():
    return pd.DataFrame({
        "category": ["a", "b", "c", "d"] * 25,
        "x": list(range(100)),
        "y": [float(value * 2) for value in range(100)],
    })


class FakeAssistant:
    def __init__(self, result):
        self.result = result
        self.questions = []

    def answer(self, question, history):
        self.questions.append((question, history))
        return self.result


class TestExpertTrainingUi(unittest.TestCase):
    def test_model_options_are_bounded_by_task(self):
        self.assertEqual(
            [option["value"] for option in ml_model_options("classification")],
            ["logistic_regression", "random_forest"],
        )
        self.assertEqual(
            [option["value"] for option in ml_model_options("regression")],
            ["linear_regression", "random_forest"],
        )
        for task in ("classification", "regression"):
            for option in ml_model_options(task):
                self.assertTrue(option["label"])
        with self.assertRaises(ValueError):
            ml_model_options("clustering")

    def test_unconfirmed_training_is_refused_before_training(self):
        df = make_classification_df()

        with patch("app.views.train_supervised_model") as train_mock:
            with self.assertRaises(ValueError) as context:
                confirm_and_train_model(
                    df,
                    "target",
                    ["group", "value"],
                    "classification",
                    confirmed=False,
                )
            with self.assertRaises(ValueError):
                confirm_and_train_model(
                    df,
                    "target",
                    ["group", "value"],
                    "classification",
                    confirmed="yes",
                )

        self.assertIn("confirm", str(context.exception).lower())
        train_mock.assert_not_called()

    def test_confirmed_training_returns_metrics_and_metadata(self):
        df = make_classification_df()

        result = confirm_and_train_model(
            df,
            "target",
            ["group", "value"],
            "classification",
            model="logistic_regression",
            confirmed=True,
        )

        self.assertEqual(result["seed"], 42)
        self.assertEqual(result["test_size"], 0.2)
        self.assertEqual(result["target"], "target")
        self.assertEqual(result["features"], ["group", "value"])
        self.assertEqual(result["model_name"], "logistic_regression")
        self.assertIn("accuracy", result["metrics"])

    def test_invalid_test_size_is_refused_after_confirmation(self):
        df = make_classification_df()

        for invalid_size in ("bad", 0, 1, 1.5, True):
            with self.subTest(test_size=invalid_size):
                with self.assertRaises(ValueError):
                    confirm_and_train_model(
                        df,
                        "target",
                        ["group", "value"],
                        "classification",
                        test_size=invalid_size,
                        confirmed=True,
                    )

    def test_format_classification_result_has_split_metrics_warnings_limits(self):
        result = confirm_and_train_model(
            make_classification_df(),
            "target",
            ["target_copy", "value"],
            "classification",
            model="logistic_regression",
            confirmed=True,
        )

        view = format_ml_result(result)

        self.assertEqual(view["task"], "classification")
        self.assertEqual(view["task_label"], "Classification")
        self.assertEqual(view["model"], "logistic_regression")
        self.assertEqual(view["target"], "target")
        self.assertEqual(view["features"], ["target_copy", "value"])
        self.assertEqual(view["test_size"], 0.2)
        self.assertEqual(view["seed"], 42)
        self.assertEqual(view["train_size"], 80)
        self.assertEqual(view["test_row_count"], 20)
        self.assertEqual(
            [label for label, _ in view["metric_rows"]],
            ["Accuracy", "Précision (pondérée)", "Rappel (pondéré)", "F1 (pondéré)"],
        )
        self.assertIsNotNone(view["confusion_matrix"])
        self.assertEqual(view["labels"], [0, 1])
        self.assertTrue(view["warnings"])
        self.assertIn("session", view["limits"].lower())
        self.assertIn("persistance", view["limits"].lower())

    def test_format_regression_result_exposes_regression_metrics(self):
        result = confirm_and_train_model(
            make_regression_df(),
            "y",
            ["category", "x"],
            "regression",
            model="linear_regression",
            confirmed=True,
        )

        view = format_ml_result(result)

        self.assertEqual(view["task"], "regression")
        self.assertEqual(view["task_label"], "Régression")
        self.assertEqual(
            [label for label, _ in view["metric_rows"]],
            ["MAE", "RMSE", "R²"],
        )
        self.assertIn("session", view["limits"].lower())

    def test_format_expert_result_handles_answer_error_and_tool_calls(self):
        success = AgentResult(
            answer="Analyse locale terminée.",
            tool_calls=[{"tool": "dataset_profile", "arguments": {}}],
        )
        failure = AgentResult(error="Outil non autorisé")

        self.assertIn("Analyse locale terminée.", format_expert_result(success))
        self.assertIn("dataset_profile", format_expert_result(success))
        formatted_error = format_expert_result(failure)
        self.assertTrue(formatted_error.startswith("Erreur :"))
        self.assertIn("Outil non autorisé", formatted_error)

    def test_build_expert_exchange_runs_assistant_and_appends_messages(self):
        assistant = FakeAssistant(AgentResult(
            answer="Réponse locale",
            tool_calls=[{"tool": "missing_summary", "arguments": {}}],
        ))

        def append_history(history, message):
            return (list(history) + [message])[-12:]

        history = build_expert_exchange(
            "Quelles valeurs manquent ?",
            [],
            lambda: assistant,
            append_history,
        )

        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["role"], "user")
        self.assertEqual(history[0]["content"], "Quelles valeurs manquent ?")
        self.assertEqual(history[1]["role"], "assistant")
        self.assertIn("Réponse locale", history[1]["content"])
        self.assertIn("missing_summary", history[1]["content"])
        self.assertEqual(assistant.questions[0][0], "Quelles valeurs manquent ?")
        self.assertEqual(assistant.questions[0][1], [])

    def test_build_expert_exchange_reports_result_and_factory_errors(self):
        error_assistant = FakeAssistant(AgentResult(error="Ollama est indisponible"))
        history = build_expert_exchange(
            "Question",
            [],
            lambda: error_assistant,
            lambda current, message: list(current) + [message],
        )
        self.assertEqual(
            history[-1]["content"],
            "Erreur : Ollama est indisponible",
        )

        def broken_factory():
            raise RuntimeError("panne locale")

        history = build_expert_exchange(
            "Question",
            [],
            broken_factory,
            lambda current, message: list(current) + [message],
        )
        self.assertEqual(history[-1]["content"], "Erreur : panne locale")


if __name__ == "__main__":
    unittest.main()
