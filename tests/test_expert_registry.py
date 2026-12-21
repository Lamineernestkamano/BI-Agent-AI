import unittest

from app.expert_registry import EXPERTS, get_expert
from app.expert_router import ExpertRouter, validate_routing_json


EXPECTED_EXPERT_IDS = {
    "data_analyst",
    "data_scientist",
    "machine_learning",
    "data_quality",
    "business_intelligence",
    "statistics",
}


class TestExpertRegistry(unittest.TestCase):
    def test_registry_has_exactly_the_six_experts(self):
        self.assertEqual(set(EXPERTS), EXPECTED_EXPERT_IDS)

    def test_expert_records_include_contract_fields(self):
        for expert_id in EXPECTED_EXPERT_IDS:
            expert = get_expert(expert_id)
            self.assertIsNotNone(expert)
            self.assertEqual(expert["name"], expert_id)
            self.assertTrue(expert["description"])
            self.assertTrue(expert["examples"])
            self.assertIsInstance(expert["allowed_tools"], list)
            self.assertTrue(expert["allowed_tools"])

    def test_unknown_expert_is_rejected(self):
        self.assertIsNone(get_expert("unknown_expert"))


class FakeOllama:
    def __init__(self, response):
        self.response = response

    def chat(self, messages):
        return self.response


class TestExpertRouter(unittest.TestCase):
    def test_valid_ollama_routing_is_accepted(self):
        route = ExpertRouter(FakeOllama(
            '{"expert_id":"statistics","reason":"Statistical question"}'
        )).route("Test a correlation")

        self.assertEqual(route["expert_id"], "statistics")
        self.assertEqual(route["source"], "ollama")

    def test_unknown_or_malformed_routing_falls_back_to_manual(self):
        malformed = ExpertRouter(FakeOllama("not-json")).route("Analyze data")
        unknown = ExpertRouter(FakeOllama(
            '{"expert_id":"unknown_expert"}'
        )).route("Analyze data")

        self.assertIsNone(malformed["expert_id"])
        self.assertEqual(malformed["source"], "manual")
        self.assertIsNone(unknown["expert_id"])
        self.assertEqual(unknown["source"], "manual")

    def test_manual_expert_selection_is_validated(self):
        router = ExpertRouter(FakeOllama("not-json"))
        self.assertEqual(
            router.route("Show me trends", manual_expert="business_intelligence")["expert_id"],
            "business_intelligence",
        )
        self.assertIsNone(router.route("Show me trends", manual_expert="unknown")["expert_id"])

    def test_validator_requires_an_allowed_expert(self):
        self.assertEqual(validate_routing_json(
            '{"expert":"data_quality"}'
        ), "data_quality")
        self.assertIsNone(validate_routing_json('{"expert_id":"unknown"}'))
        self.assertIsNone(validate_routing_json('["data_analyst"]'))


if __name__ == "__main__":
    unittest.main()
