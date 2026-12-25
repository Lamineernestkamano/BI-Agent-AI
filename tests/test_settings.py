import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from biai_core.settings import Settings


class TestSettings(unittest.TestCase):
    def test_defaults_are_local_and_loopback(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"BIAI_DATA_DIR": tmp}, clear=True):
                settings = Settings()
        self.assertEqual(settings.api_host, "127.0.0.1")
        self.assertEqual(settings.api_port, 8000)
        self.assertEqual(settings.data_dir, Path(tmp))
        self.assertEqual(settings.artifacts_dir, Path(tmp) / "artifacts")
        self.assertEqual(settings.resolved_database_url, f"sqlite:///{(Path(tmp) / 'metadata.db').as_posix()}")

    def test_explicit_database_url_overrides_derived(self):
        settings = Settings(data_dir=Path("ignored"), database_url="sqlite:///custom.db")
        self.assertEqual(settings.resolved_database_url, "sqlite:///custom.db")

    def test_env_prefix_overrides_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"BIAI_DATA_DIR": tmp, "BIAI_API_PORT": "9001", "BIAI_API_HOST": "127.0.0.1"}
            with patch.dict(os.environ, env, clear=True):
                settings = Settings()
        self.assertEqual(settings.api_port, 9001)
        self.assertEqual(settings.data_dir, Path(tmp))
