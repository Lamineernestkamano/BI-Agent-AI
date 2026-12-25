import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import biai_api.main as api_main
from biai_api.main import create_app
from biai_core.settings import Settings


class TestApiHealth(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data_dir = Path(self.tmp.name) / "data"
        self.settings = Settings(data_dir=self.data_dir, database_url=None)

    def test_health_runs_migrations_and_reports_local_checks(self):
        with TestClient(create_app(self.settings)) as client:
            response = client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "status": "ok",
            "checks": {"metadata": "ok", "artifacts": "ok"},
        })
        self.assertTrue((self.data_dir / "metadata.db").is_file())
        self.assertTrue((self.data_dir / "artifacts").is_dir())

    def test_health_failure_returns_503_without_leaking_details(self):
        class BrokenEngine:
            def connect(self):
                raise RuntimeError("sqlite:///secret/path")

        app = create_app(self.settings)
        with TestClient(app) as client:
            app.state.metadata_engine = BrokenEngine()
            response = client.get("/api/v1/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["status"], "error")
        self.assertEqual(response.json()["checks"], {"metadata": "error", "artifacts": "ok"})
        self.assertNotIn("secret", response.text.lower())
        self.assertNotIn(str(self.data_dir), response.text)

    def test_openapi_lists_versioned_health_route(self):
        with TestClient(create_app(self.settings)) as client:
            response = client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        spec = response.json()
        self.assertEqual(spec["info"]["title"], "BI Agent AI API")
        self.assertIn("/api/v1/health", spec["paths"])

    def test_run_binds_loopback_by_default(self):
        with patch.dict(os.environ, {"BIAI_DATA_DIR": str(self.data_dir)}, clear=True):
            settings = Settings()
        with patch("biai_api.main.uvicorn.run") as uvicorn_run:
            api_main.run(settings)
        self.assertEqual(uvicorn_run.call_args.kwargs["host"], "127.0.0.1")
        self.assertEqual(uvicorn_run.call_args.kwargs["port"], 8000)
