import unittest

from app.expert_registry import EXPERTS
from app.expert_router import ExpertRouter
from app.ui_shell import VIEWS
from app.views import expert_cards, route_expert_question, select_expert


class FakeOllama:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def chat(self, messages):
        self.calls.append(messages)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class TestExpertView(unittest.TestCase):
    def test_navigation_includes_experts(self):
        self.assertIn("Experts", VIEWS)
        self.assertLess(VIEWS.index("Experts"), VIEWS.index("Assistant"))

    def test_expert_cards_cover_all_registered_experts(self):
        cards = expert_cards()

        self.assertEqual([card["id"] for card in cards], list(EXPERTS))
        for card in cards:
            self.assertTrue(card["label"])
            self.assertTrue(card["description"])
            self.assertTrue(card["examples"])
            self.assertTrue(card["allowed_tools"])

    def test_expert_cards_are_detached_from_registry(self):
        cards = expert_cards()
        cards[0]["allowed_tools"].append("mutated_tool")

        fresh_cards = expert_cards()

        self.assertNotIn("mutated_tool", fresh_cards[0]["allowed_tools"])

    def test_manual_selection_accepts_only_registered_experts(self):
        self.assertEqual(select_expert("statistics")["id"], "statistics")
        self.assertIsNone(select_expert("unknown_expert"))
        self.assertIsNone(select_expert(None))
        self.assertIsNone(select_expert(42))

    def test_question_is_routed_to_registered_expert(self):
        router = ExpertRouter(FakeOllama(
            '{"expert_id":"statistics","reason":"Question statistique"}'
        ))

        route = route_expert_question(
            "La distribution est-elle normale ?",
            router=router,
        )

        self.assertEqual(route["expert_id"], "statistics")
        self.assertEqual(route["source"], "ollama")
        self.assertEqual(route["reason"], "Question statistique")

    def test_manual_expert_choice_skips_ollama(self):
        ollama = FakeOllama(RuntimeError("Ollama unavailable"))
        router = ExpertRouter(ollama)

        route = route_expert_question(
            "Combien de doublons ?",
            router=router,
            manual_expert="data_quality",
        )

        self.assertEqual(route["expert_id"], "data_quality")
        self.assertEqual(route["source"], "manual")
        self.assertEqual(ollama.calls, [])

    def test_unavailable_ollama_falls_back_to_manual_suggestions(self):
        router = ExpertRouter(FakeOllama(RuntimeError("Ollama unavailable")))

        route = route_expert_question("Question sans routeur", router=router)

        self.assertIsNone(route["expert_id"])
        self.assertEqual(route["source"], "manual")
        self.assertEqual(route["suggestions"], list(EXPERTS))
        self.assertTrue(route["reason"])

    def test_invalid_routed_expert_falls_back_to_manual(self):
        router = ExpertRouter(FakeOllama('{"expert_id":"unknown_expert"}'))

        route = route_expert_question("Question", router=router)

        self.assertIsNone(route["expert_id"])
        self.assertEqual(route["source"], "manual")
        self.assertEqual(route["suggestions"], list(EXPERTS))

    def test_router_exception_falls_back_to_manual(self):
        class BrokenRouter:
            def route(self, question):
                raise RuntimeError("broken")

        route = route_expert_question("Question", router=BrokenRouter())

        self.assertIsNone(route["expert_id"])
        self.assertEqual(route["source"], "manual")
        self.assertEqual(route["suggestions"], list(EXPERTS))

    def test_empty_question_returns_manual_suggestions_without_calling_ollama(self):
        ollama = FakeOllama('{"expert_id":"statistics"}')
        router = ExpertRouter(ollama)

        route = route_expert_question("   ", router=router)

        self.assertIsNone(route["expert_id"])
        self.assertEqual(route["source"], "manual")
        self.assertEqual(route["suggestions"], list(EXPERTS))
        self.assertEqual(ollama.calls, [])

    def test_invalid_manual_expert_selection_returns_manual_fallback(self):
        router = ExpertRouter(FakeOllama('{"expert_id":"statistics"}'))

        route = route_expert_question(
            "Question",
            router=router,
            manual_expert="unknown_expert",
        )

        self.assertIsNone(route["expert_id"])
        self.assertEqual(route["source"], "manual")
        self.assertEqual(route["suggestions"], list(EXPERTS))

    def test_non_string_expert_id_from_custom_router_is_rejected(self):
        class OddRouter:
            def route(self, question):
                return {
                    "expert_id": ["statistics"],
                    "source": "ollama",
                    "reason": 3,
                }

        route = route_expert_question("Question", router=OddRouter())

        self.assertIsNone(route["expert_id"])
        self.assertEqual(route["source"], "manual")
        self.assertEqual(route["suggestions"], list(EXPERTS))


if __name__ == "__main__":
    unittest.main()
