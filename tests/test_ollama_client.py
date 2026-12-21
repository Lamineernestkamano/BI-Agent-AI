import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from app.ollama_client import (
    OllamaClient,
    OllamaModelNotFoundError,
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


class TestOllamaClient(unittest.TestCase):

    def test_default_configuration(self):
        client = OllamaClient()

        self.assertEqual(client.url, "http://localhost:11434")
        self.assertEqual(client.model, "qwen2.5:7b")

    @patch("app.ollama_client.urlopen")
    def test_valid_chat_response(self, urlopen):
        payload = json.dumps({
            "message": {"role": "assistant", "content": "Analyse terminée."}
        }).encode("utf-8")
        urlopen.return_value = FakeResponse(payload)

        response = OllamaClient().chat([
            {"role": "user", "content": "Résume les données"}
        ])

        self.assertEqual(response, "Analyse terminée.")

    @patch("app.ollama_client.urlopen", side_effect=URLError("offline"))
    def test_unavailable_ollama_is_explicit(self, urlopen):
        with self.assertRaises(OllamaUnavailableError):
            OllamaClient().chat([
                {"role": "user", "content": "Bonjour"}
            ])

    def test_default_timeout_allows_slow_local_models(self):
        self.assertGreaterEqual(OllamaClient().timeout_seconds, 120)

    @patch("app.ollama_client.urlopen", side_effect=TimeoutError("timed out"))
    def test_timeout_is_distinct_from_unavailable(self, urlopen):
        with self.assertRaises(OllamaTimeoutError) as context:
            OllamaClient(timeout_seconds=5).chat([
                {"role": "user", "content": "Bonjour"}
            ])

        self.assertIsInstance(context.exception, OllamaUnavailableError)
        self.assertIn("délai", str(context.exception).lower())
        self.assertNotIn("indisponible", str(context.exception).lower())

    @patch(
        "app.ollama_client.urlopen",
        side_effect=URLError(TimeoutError("timed out")),
    )
    def test_url_error_wrapping_timeout_is_a_timeout(self, urlopen):
        with self.assertRaises(OllamaTimeoutError):
            OllamaClient(timeout_seconds=5).chat([
                {"role": "user", "content": "Bonjour"}
            ])

    def test_environment_configuration_is_used(self):
        from unittest.mock import patch

        with patch.dict(
            "os.environ",
            {"OLLAMA_URL": "http://ollama.local:11434", "OLLAMA_MODEL": "mistral"},
        ):
            client = OllamaClient()

        self.assertEqual(client.url, "http://ollama.local:11434")
        self.assertEqual(client.model, "mistral")

    @patch("app.ollama_client.urlopen")
    def test_invalid_json_is_response_error(self, urlopen):
        urlopen.return_value = FakeResponse(b"not json")

        with self.assertRaises(OllamaResponseError):
            OllamaClient().chat([{"role": "user", "content": "Bonjour"}])

    @patch(
        "app.ollama_client.urlopen",
        side_effect=HTTPError(
            "http://localhost:11434/api/chat",
            404,
            "model not found",
            {},
            None,
        ),
    )
    def test_model_not_found_is_distinct(self, urlopen):
        with self.assertRaises(OllamaModelNotFoundError):
            OllamaClient().chat([{"role": "user", "content": "Bonjour"}])


if __name__ == "__main__":
    unittest.main()
