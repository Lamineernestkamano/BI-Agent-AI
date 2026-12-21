import io
import json
import unittest
from unittest.mock import patch
from urllib.error import URLError

from app.ollama_client import OllamaClient, OllamaUnavailableError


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


if __name__ == "__main__":
    unittest.main()
