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
        opener=None,
    ):
        self.url = (url or os.getenv("OLLAMA_URL", "http://localhost:11434")).rstrip("/")
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
        self.timeout_seconds = timeout_seconds
        self._opener = opener

        if not self.url.startswith(("http://", "https://")):
            raise ValueError("OLLAMA_URL doit commencer par http:// ou https://.")

    def _open(self, request, timeout):
        return (self._opener or urlopen)(request, timeout=timeout)

    def chat(self, messages):
        if not isinstance(messages, list) or not messages:
            raise ValueError("Les messages doivent être une liste non vide.")

        payload = json.dumps({
            "model": self.model,
            "messages": messages,
            "stream": True,
        }).encode("utf-8")
        request = Request(
            f"{self.url}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        content_parts = []
        try:
            with self._open(request, self.timeout_seconds) as response:
                for raw_line in response:
                    try:
                        if isinstance(raw_line, bytes):
                            line = raw_line.decode("utf-8").strip()
                        else:
                            line = str(raw_line).strip()
                    except UnicodeDecodeError as error:
                        raise OllamaResponseError(
                            "Ollama a renvoyé une réponse invalide."
                        ) from error
                    if not line:
                        continue
                    try:
                        body = json.loads(line)
                    except json.JSONDecodeError as error:
                        raise OllamaResponseError(
                            "Ollama a renvoyé une réponse invalide."
                        ) from error
                    if not isinstance(body, dict) or body.get("error"):
                        raise OllamaResponseError(
                            "Ollama a renvoyé une réponse invalide."
                        )
                    message = body.get("message")
                    if message is None:
                        if body.get("done") is True:
                            continue
                        raise OllamaResponseError(
                            "Ollama a renvoyé une réponse invalide."
                        )
                    if not isinstance(message, dict):
                        raise OllamaResponseError(
                            "Ollama a renvoyé une réponse invalide."
                        )
                    chunk = message.get("content")
                    if chunk is None:
                        if body.get("done") is True:
                            continue
                        raise OllamaResponseError(
                            "Ollama a renvoyé une réponse invalide."
                        )
                    if not isinstance(chunk, str):
                        raise OllamaResponseError(
                            "Ollama a renvoyé une réponse invalide."
                        )
                    content_parts.append(chunk)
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

        content = "".join(content_parts)
        if not content.strip():
            raise OllamaResponseError("Ollama a renvoyé une réponse vide.")

        return content
