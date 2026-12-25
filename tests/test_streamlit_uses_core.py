import ast
import unittest
from pathlib import Path

import app.views as views
from biai_core.ai.expert_assistant import ExpertAssistant
from biai_core.ml.supervised import train_supervised_model

LEGACY_MODULES = {
    "analyzer", "chart_recommender", "question_recommender", "ml_tools",
    "ollama_client", "agent", "agent_tools", "expert_assistant",
    "expert_registry", "expert_router", "expert_tools",
}


class TestStreamlitUsesCore(unittest.TestCase):
    def test_views_exports_core_objects(self):
        self.assertIs(views.ExpertAssistant, ExpertAssistant)
        self.assertIs(views.train_supervised_model, train_supervised_model)

    def test_streamlit_entrypoints_do_not_import_legacy_engine_modules(self):
        root = Path(__file__).resolve().parents[1]
        for relative in ("app/app.py", "app/views.py"):
            tree = ast.parse((root / relative).read_text(encoding="utf-8"))
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.split(".")[0])
            self.assertEqual(imported & LEGACY_MODULES, set(), relative)
