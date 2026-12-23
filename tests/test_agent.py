import json
import unittest

import pandas as pd

from app.agent import (
    DataAnalysisAgent,
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)
from app.agent_tools import ToolRegistry


class FakeOllama:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def chat(self, messages):
        self.calls.append(messages)
        if isinstance(self.responses[0], Exception):
            raise self.responses.pop(0)
        return self.responses.pop(0)


class TestDataAnalysisAgent(unittest.TestCase):

    def setUp(self):
        self.registry = ToolRegistry(pd.DataFrame({
            "value": [1, 1, 2],
            "category": ["a", "a", "b"],
        }))

    def test_executes_allowed_tool_and_answers(self):
        ollama = FakeOllama([
            '{"tool":"duplicates","arguments":{}}',
            "Il y a une ligne supplémentaire dupliquée.",
        ])

        result = DataAnalysisAgent(self.registry, ollama).answer(
            "Combien de doublons ?",
            [],
        )

        self.assertEqual(result.answer, "Il y a une ligne supplémentaire dupliquée.")
        self.assertEqual(result.tool_calls[0]["tool"], "duplicates")

    def test_rejects_malformed_tool_request(self):
        ollama = FakeOllama(["not-json"])

        result = DataAnalysisAgent(self.registry, ollama).answer(
            "Analyse les données",
            [],
        )

        self.assertIn("outil", result.error.lower())
        self.assertEqual(result.tool_calls, [])

    def test_rejects_unknown_tool_request(self):
        ollama = FakeOllama(['{"tool":"delete_data","arguments":{}}'])

        result = DataAnalysisAgent(self.registry, ollama).answer(
            "Supprime les données",
            [],
        )

        self.assertIn("outil", result.error.lower())
        self.assertEqual(result.tool_calls, [])

    def test_unavailable_ollama_uses_local_fallback(self):
        ollama = FakeOllama([OllamaUnavailableError("offline")])

        result = DataAnalysisAgent(self.registry, ollama).answer(
            "Quel est le résumé général ?",
            [],
        )

        self.assertEqual(result.error, "")
        self.assertIn("Ollama est indisponible", result.answer)
        self.assertIn("explication IA", result.answer)
        self.assertIn("total_rows", result.answer)
        self.assertEqual(
            result.tool_calls,
            [{"tool": "dataset_summary", "arguments": {}}],
        )
        self.assertEqual(len(ollama.calls), 1)

    def test_outlier_typo_uses_local_outliers_fallback_on_outage(self):
        registry = ToolRegistry(pd.DataFrame({
            "value": [10.0, 11.0, 12.0, 13.0, 14.0, 1000.0],
        }))
        ollama = FakeOllama([OllamaUnavailableError("offline")])

        result = DataAnalysisAgent(registry, ollama).answer(
            "affiche moi les valeurs aberant",
            [],
        )

        self.assertEqual(result.error, "")
        self.assertIn("Ollama est indisponible", result.answer)
        self.assertEqual(
            result.tool_calls,
            [{"tool": "outliers", "arguments": {}}],
        )
        self.assertIn("outlier_values", result.answer)
        self.assertIn("1000.0", result.answer)
        self.assertEqual(len(ollama.calls), 1)

    def test_explanation_prompt_compacts_large_outlier_payload(self):
        data = {}
        for index in range(7):
            data[f"col_{index}"] = [10.0, 11.0, 12.0, 13.0, 14.0] * 20 + [
                1000.0 + offset for offset in range(30)
            ]
        registry = ToolRegistry(pd.DataFrame(data))
        ollama = FakeOllama([
            '{"tool":"outliers","arguments":{}}',
            "Explication locale.",
        ])

        result = DataAnalysisAgent(registry, ollama).answer(
            "affiche moi les valeurs aberrantes",
            [],
        )

        self.assertEqual(result.answer, "Explication locale.")
        payload = ollama.calls[1][-1]["content"]
        self.assertLess(len(payload), 1000)
        self.assertIn("count=30", payload)
        for index in range(7):
            self.assertIn(f"col_{index}", payload)

    def test_outlier_timeout_fallback_is_compact_and_readable(self):
        data = {}
        for index in range(7):
            data[f"col_{index}"] = [10.0, 11.0, 12.0, 13.0, 14.0] * 20 + [
                1000.0 + offset for offset in range(30)
            ]
        registry = ToolRegistry(pd.DataFrame(data))
        ollama = FakeOllama([
            '{"tool":"outliers","arguments":{}}',
            OllamaTimeoutError("délai dépassé"),
        ])

        result = DataAnalysisAgent(registry, ollama).answer(
            "affiche moi les valeurs aberrante",
            [],
        )

        self.assertEqual(result.error, "")
        self.assertIn("pas répondu à temps", result.answer)
        self.assertIn("Aucune explication IA", result.answer)
        self.assertIn("Valeurs aberrantes", result.answer)
        self.assertNotIn('{"tool"', result.answer)
        self.assertLess(len(result.answer), 1200)
        for index in range(7):
            self.assertIn(f"col_{index}: outlier_count=30", result.answer)

    def test_history_is_bounded_before_sending_to_ollama(self):
        ollama = FakeOllama([
            '{"tool":null,"arguments":{}}',
            "Réponse.",
        ])
        history = [
            {"role": "user", "content": "question précédente"},
            {
                "role": "assistant",
                "content": "x" * 500 + "SENTINEL_PREVIOUS_ANSWER",
            },
        ]

        result = DataAnalysisAgent(self.registry, ollama).answer(
            "Nouvelle question",
            history,
        )

        self.assertEqual(result.error, "")
        sent = json.dumps(ollama.calls[0], ensure_ascii=False)
        self.assertNotIn("SENTINEL_PREVIOUS_ANSWER", sent)
        self.assertLess(len(sent), 2500)

    def test_invalid_ollama_response_is_not_outage(self):
        ollama = FakeOllama([OllamaResponseError("réponse invalide")])

        result = DataAnalysisAgent(self.registry, ollama).answer(
            "Résume",
            [],
        )

        self.assertIn("réponse", result.error.lower())
        self.assertNotIn("indisponible", result.error.lower())

    def test_timeout_uses_local_fallback_and_distinguishes_delay(self):
        df = pd.DataFrame({
            "montant_gnf": [100.0 + index for index in range(120)],
            "id_transaction": ["T0"] * 45 + ["T1"] * 40 + ["T2"] * 35,
        })
        cases = (
            (
                "Quelle est la distribution de montant_gnf ?",
                "numeric_statistics",
                "montant_gnf",
                "mean",
            ),
            (
                "Quelle catégorie est la plus fréquente dans id_transaction ?",
                "categorical_summary",
                "id_transaction",
                "most_frequent",
            ),
        )
        for question, expected_tool, expected_column, expected_key in cases:
            with self.subTest(question=question):
                ollama = FakeOllama([OllamaTimeoutError("délai dépassé")])
                result = DataAnalysisAgent(ToolRegistry(df), ollama).answer(
                    question,
                    [],
                )

                self.assertEqual(result.error, "")
                self.assertIn("pas répondu à temps", result.answer)
                self.assertNotIn("indisponible", result.answer.lower())
                self.assertIn("explication IA", result.answer)
                self.assertIn(expected_key, result.answer)
                self.assertEqual(
                    result.tool_calls,
                    [{
                        "tool": expected_tool,
                        "arguments": {"column": expected_column},
                    }],
                )
                self.assertEqual(len(ollama.calls), 1)

    def test_explanation_timeout_returns_local_result_without_ai_claim(self):
        ollama = FakeOllama([
            '{"tool":"numeric_statistics","arguments":{"column":"value"}}',
            OllamaTimeoutError("délai dépassé"),
        ])

        result = DataAnalysisAgent(self.registry, ollama).answer(
            "Distribution de value ?",
            [],
        )

        self.assertEqual(result.error, "")
        self.assertIn("pas répondu à temps", result.answer)
        self.assertIn("explication IA", result.answer)
        self.assertIn("mean", result.answer)
        self.assertEqual(
            result.tool_calls,
            [{"tool": "numeric_statistics", "arguments": {"column": "value"}}],
        )
        self.assertEqual(len(ollama.calls), 2)

    def test_preview_is_not_used_for_categorical_frequency_question(self):
        df = pd.DataFrame({
            "id_transaction": ["T0"] * 45 + ["T1"] * 40 + ["T2"] * 35,
        })
        ollama = FakeOllama([
            '{"tool":"preview","arguments":{}}',
            "La catégorie la plus fréquente est T0.",
        ])

        result = DataAnalysisAgent(ToolRegistry(df), ollama).answer(
            "Quelle catégorie est la plus fréquente dans id_transaction ?",
            [],
        )

        self.assertEqual(result.error, "")
        self.assertEqual(
            result.tool_calls,
            [{
                "tool": "categorical_summary",
                "arguments": {"column": "id_transaction"},
            }],
        )


if __name__ == "__main__":
    unittest.main()
