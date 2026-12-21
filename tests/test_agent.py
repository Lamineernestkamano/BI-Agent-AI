import unittest

import pandas as pd

from app.agent import (
    DataAnalysisAgent,
    OllamaResponseError,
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

    def test_unavailable_ollama_is_explicit(self):
        ollama = FakeOllama([OllamaUnavailableError("offline")])

        result = DataAnalysisAgent(self.registry, ollama).answer(
            "Résume",
            [],
        )

        self.assertIsNotNone(result.error)
        self.assertIn("indisponible", result.error.lower())

    def test_invalid_ollama_response_is_not_outage(self):
        ollama = FakeOllama([OllamaResponseError("réponse invalide")])

        result = DataAnalysisAgent(self.registry, ollama).answer(
            "Résume",
            [],
        )

        self.assertIn("réponse", result.error.lower())
        self.assertNotIn("indisponible", result.error.lower())


if __name__ == "__main__":
    unittest.main()
