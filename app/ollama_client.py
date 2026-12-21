import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class OllamaUnavailableError(RuntimeError):
    pass


class OllamaTimeoutError(OllamaUnavailableError):
    pass


class OllamaResponseError(RuntimeError):
    pass


class OllamaModelNotFoundError(RuntimeError):
    pass


_TIMEOUT_MESSAGE = (
    "Ollama n’a pas répondu dans le délai imparti. Le modèle local est "
    "peut-être lent ou surchargé ; réessayez."
)


def _is_timeout_error(error):
    if isinstance(error, TimeoutError):
        return True
    if isinstance(error, URLError):
        reason = error.reason
        if isinstance(reason, TimeoutError):
            return True
        if isinstance(reason, str) and ("timed out" in reason.lower() or "timeout" in reason.lower()):
            return True
    return False


class OllamaClient:
    def __init__(
        self,
        url=None,
        model=None,
        timeout_seconds=120,
    ):
        self.url = (url or os.getenv("OLLAMA_URL", "http://localhost:11434")).rstrip("/")
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
        self.timeout_seconds = timeout_seconds

        if not self.url.startswith(("http://", "https://")):
            raise ValueError("OLLAMA_URL doit commencer par http:// ou https://.")

    def chat(self, messages):
        if not isinstance(messages, list) or not messages:
            raise ValueError("Les messages doivent être une liste non vide.")

        payload = json.dumps({
            "model": self.model,
            "messages": messages,
            "stream": False,
        }).encode("utf-8")
        request = Request(
            f"{self.url}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                raw_body = response.read().decode("utf-8")
        except HTTPError as error:
            if error.code == 404:
                raise OllamaModelNotFoundError(
                    f"Le modèle Ollama '{self.model}' est introuvable."
                ) from error
            if error.code in (408, 504):
                raise OllamaTimeoutError(_TIMEOUT_MESSAGE) from error
            raise OllamaUnavailableError(
                "Ollama est indisponible. Vérifiez que le service est démarré "
                "et que l’URL/configuration sont accessibles."
            ) from error
        except (URLError, TimeoutError, OSError) as error:
            if _is_timeout_error(error):
                raise OllamaTimeoutError(_TIMEOUT_MESSAGE) from error
            raise OllamaUnavailableError(
                "Ollama est indisponible. Vérifiez que le service est démarré "
                "et que l’URL/configuration sont accessibles."
            ) from error

        try:
            body = json.loads(raw_body)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise OllamaResponseError(
                "Ollama a renvoyé une réponse invalide."
            ) from error

        try:
            content = body["message"]["content"]
        except (KeyError, TypeError) as error:
            raise OllamaResponseError(
                "Ollama a renvoyé une réponse invalide."
            ) from error

        if not isinstance(content, str) or not content.strip():
            raise OllamaResponseError("Ollama a renvoyé une réponse vide.")

        return content
