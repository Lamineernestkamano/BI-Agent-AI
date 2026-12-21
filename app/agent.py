import json
from dataclasses import dataclass, field

try:
    from .ollama_client import (
        OllamaResponseError,
        OllamaUnavailableError,
    )
except ImportError:
    from ollama_client import OllamaResponseError, OllamaUnavailableError


@dataclass
class AgentResult:
    answer: str = ""
    tool_calls: list = field(default_factory=list)
    error: str = ""


class DataAnalysisAgent:
    def __init__(self, registry, ollama_client):
        self.registry = registry
        self.ollama_client = ollama_client

    def answer(self, question: str, history):
        allowed_tools = ", ".join(sorted(self.registry.tools))
        system_prompt = (
            "Vous êtes un agent d'analyse locale. Choisissez au plus un outil "
            "nécessaire pour répondre à la question. Répondez uniquement avec "
            'un objet JSON: {"tool":"nom","arguments":{}} ou '
            '{"tool":null,"arguments":{}}. '
            f"Outils autorisés: {allowed_tools}. "
            "Ne proposez jamais de code arbitraire ou de modification."
        )
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(history[-6:])
        messages.append({"role": "user", "content": question})

        try:
            request_text = self.ollama_client.chat(messages)
        except OllamaUnavailableError as error:
            return AgentResult(error=f"Ollama est indisponible: {error}")
        except OllamaResponseError as error:
            return AgentResult(error=str(error))

        try:
            request = json.loads(request_text)
        except (json.JSONDecodeError, TypeError):
            return AgentResult(error="Réponse Ollama invalide : demande d'outil incorrecte.")

        if not isinstance(request, dict):
            return AgentResult(error="Réponse Ollama invalide : demande d'outil incorrecte.")

        tool_name = request.get("tool")
        arguments = request.get("arguments", {})
        if tool_name is None:
            tool_calls = []
        else:
            if tool_name not in self.registry.tools:
                return AgentResult(error=f"Outil non autorisé demandé : {tool_name}")
            if not isinstance(arguments, dict):
                return AgentResult(error="Arguments d'outil invalides.")
            try:
                tool_result = self.registry.execute(tool_name, arguments)
            except (ValueError, KeyError) as error:
                return AgentResult(error=f"Erreur d'exécution de l'outil : {error}")
            tool_calls = [{"tool": tool_name, "arguments": arguments}]

            final_messages = [
                {
                    "role": "system",
                    "content": (
                        "Expliquez les résultats locaux fournis. Ne les inventez pas "
                        "et distinguez faits calculés et interprétation."
                    )
                },
                {"role": "user", "content": question},
                {
                    "role": "assistant",
                    "content": json.dumps(
                        {"tool": tool_name, "result": tool_result},
                        ensure_ascii=False,
                    ),
                },
            ]
            try:
                answer = self.ollama_client.chat(final_messages)
            except OllamaUnavailableError as error:
                return AgentResult(
                    tool_calls=tool_calls,
                    error=f"Ollama est indisponible: {error}",
                )
            except OllamaResponseError as error:
                return AgentResult(
                    tool_calls=tool_calls,
                    error=str(error),
                )
            return AgentResult(answer=answer, tool_calls=tool_calls)

        try:
            answer = self.ollama_client.chat([
                {"role": "system", "content": "Répondez à partir des données disponibles sans inventer de chiffres."},
                {"role": "user", "content": question},
            ])
        except OllamaUnavailableError as error:
            return AgentResult(error=f"Ollama est indisponible: {error}")
        except OllamaResponseError as error:
            return AgentResult(error=str(error))
        return AgentResult(answer=answer)
