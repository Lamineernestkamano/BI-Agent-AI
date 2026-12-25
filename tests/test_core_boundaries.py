import ast
import unittest
from pathlib import Path

import biai_api
import biai_core

PROHIBITED = {"streamlit", "fastapi", "starlette", "uvicorn", "plotly", "app", "biai_api"}


class TestCoreBoundaries(unittest.TestCase):
    def test_packages_are_importable(self):
        self.assertTrue(biai_core.__file__)
        self.assertTrue(biai_api.__file__)

    def test_core_has_no_ui_or_api_imports(self):
        root = Path(__file__).resolve().parents[1] / "packages" / "biai_core"
        offenders = []
        for path in root.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module]
                for name in names:
                    if name.split(".")[0] in PROHIBITED:
                        offenders.append((str(path.relative_to(root)), name))
        self.assertEqual(offenders, [])
