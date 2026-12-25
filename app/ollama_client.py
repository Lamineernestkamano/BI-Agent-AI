from urllib.request import urlopen

from biai_core.ai.ollama_client import (
    OllamaClient as _CoreOllamaClient,
    OllamaModelNotFoundError,
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)


class OllamaClient(_CoreOllamaClient):
    def __init__(self, url=None, model=None, timeout_seconds=120):
        super().__init__(
            url=url,
            model=model,
            timeout_seconds=timeout_seconds,
            opener=lambda request, timeout: urlopen(request, timeout=timeout),
        )
