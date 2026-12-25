import io
import json
import unittest
from unittest.mock import patch

import app.agent as legacy_agent
import app.agent_tools as legacy_agent_tools
import app.expert_assistant as legacy_assistant
import app.expert_registry as legacy_registry
import app.expert_router as legacy_router
import app.expert_tools as legacy_tools
import app.ollama_client as legacy_ollama
from biai_core.ai import agent as core_agent
from biai_core.ai import agent_tools as core_agent_tools
from biai_core.ai import expert_assistant as core_assistant
from biai_core.ai import expert_registry as core_registry
from biai_core.ai import expert_router as core_router
from biai_core.ai import expert_tools as core_tools
from biai_core.ai import ollama_client as core_ollama
from biai_core.ai.ollama_client import OllamaClient
from biai_core.contracts.llm import LLMProvider


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


class TestCoreAi(unittest.TestCase):
    def test_ollama_client_satisfies_llm_provider(self):
        self.assertIsInstance(OllamaClient(), LLMProvider)

    @patch("biai_core.ai.ollama_client.urlopen")
    def test_core_ollama_uses_core_urlopen_patch_path(self, urlopen):
        payload = json.dumps({"message": {"role": "assistant", "content": "ok"}, "done": True})
        urlopen.return_value = FakeResponse(payload.encode("utf-8") + b"\n")
        self.assertEqual(
            OllamaClient().chat([{"role": "user", "content": "Bonjour"}]),
            "ok",
        )

    def test_wrappers_share_core_symbols(self):
        self.assertIs(legacy_assistant.ExpertAssistant, core_assistant.ExpertAssistant)
        self.assertIs(legacy_agent.DataAnalysisAgent, core_agent.DataAnalysisAgent)
        self.assertIs(legacy_agent.OllamaTimeoutError, core_ollama.OllamaTimeoutError)
        self.assertIs(legacy_ollama.OllamaUnavailableError, core_ollama.OllamaUnavailableError)
        self.assertIs(legacy_registry.EXPERTS, core_registry.EXPERTS)
        self.assertIs(legacy_tools.ExpertTools, core_tools.ExpertTools)
        self.assertIs(legacy_router.ExpertRouter, core_router.ExpertRouter)
        self.assertIs(legacy_agent_tools.ToolRegistry, core_agent_tools.ToolRegistry)
