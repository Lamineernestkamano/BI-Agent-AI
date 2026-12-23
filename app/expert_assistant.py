"""Expert-scoped bounded analysis assistant with local template fallback."""

import json
import unicodedata

import pandas as pd

try:
    from .agent import AgentResult
    from .expert_registry import get_expert
    from .expert_tools import ExpertTools
    from .ollama_client import (
        OllamaResponseError,
        OllamaTimeoutError,
        OllamaUnavailableError,
    )
except ImportError:
    from agent import AgentResult
    from expert_registry import get_expert
    from expert_tools import ExpertTools
    from ollama_client import (
        OllamaResponseError,
        OllamaTimeoutError,
        OllamaUnavailableError,
    )


HISTORY_LIMIT = 6
MAX_HISTORY_CONTENT = 4000

ML_BLOCKED_TOOLS = {
    "validate_supervised_task",
    "train_supervised_model",
    "predict",
}

ML_FORM_MESSAGE = (
    "L’entraînement et la prédiction Machine Learning s’effectuent uniquement "
    "via le formulaire explicite de la page Experts, avec confirmation de "
    "l’utilisateur. Aucun entraînement n’est lancé automatiquement depuis le chat."
)

_FALLBACK_RULES = {
    "data_analyst": [
        (("doublon",), "duplicate_summary"),
        (("manquant", "null", "vide"), "missing_summary"),
        (("profil", "resum", "apercu", "description", "jeu de donnees"), "dataset_profile"),
        (("categor", "modalite", "texte"), "categorical_summary"),
        (("numer", "moyenne", "median", "distribution", "statisti"), "numeric_summary"),
    ],
    "data_scientist": [
        (("correl", "relation", "lien"), "correlation_summary"),
        (("decri", "statisti", "distribution", "resum", "moyenne"), "descriptive_statistics"),
    ],
    "data_quality": [
        (("doublon",), "duplicate_summary"),
        (("manquant", "null", "vide"), "missing_summary"),
        (("aberr", "aberant", "outlier"), "outliers"),
        (("inutile", "constant", "vide"), "unused_columns"),
        (("recommand", "prepar"), "quality_recommendations"),
    ],
    "business_intelligence": [
        (("graph", "visual", "diagram", "chart", "courbe"), "chart_recommendations"),
        (("kpi", "tableau", "indicateur"), "dashboard_metrics"),
    ],
    "statistics": [
        (("correl", "relation", "lien"), "correlation_summary"),
        (("decri", "statisti", "distribution", "resum", "moyenne"), "descriptive_statistics"),
    ],
}

_DEFAULT_FALLBACK_TOOLS = {
    "data_analyst": "dataset_profile",
    "data_scientist": "descriptive_statistics",
    "data_quality": "quality_recommendations",
    "business_intelligence": "dashboard_metrics",
    "statistics": "descriptive_statistics",
}

UNAVAILABLE_REASON = "Ollama est indisponible : analyse locale de secours."
TIMEOUT_REASON = "Ollama n’a pas répondu à temps : analyse locale de secours."


def _normalize_text(text):
    if not isinstance(text, str):
        return ""
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(
        character for character in normalized if not unicodedata.combining(character)
    ).lower()


def local_fallback_tool(expert_id, question):
    """Choose an allowed, argument-free local tool for an offline fallback."""
    expert = get_expert(expert_id)
    if expert is None:
        return None, {}
    if not isinstance(question, str) or not question.strip():
        return None, {}
    normalized = _normalize_text(question)
    chosen = None
    for keywords, tool_name in _FALLBACK_RULES.get(expert_id, []):
        if any(keyword in normalized for keyword in keywords):
            chosen = tool_name
            break
    if chosen is None:
        chosen = _DEFAULT_FALLBACK_TOOLS.get(expert_id)
    if chosen is None or chosen not in expert["allowed_tools"]:
        return None, {}
    return chosen, {}


class ExpertAssistant:
    def __init__(self, df, expert_id, ollama_client=None):
        if not isinstance(df, pd.DataFrame):
            raise TypeError("df must be a pandas DataFrame")
        expert = get_expert(expert_id)
        if expert is None:
            raise ValueError(f"Expert inconnu : {expert_id}")
        self.df = df
        self.expert_id = expert_id
        self.expert = expert
        self.ollama_client = ollama_client
        self.tools = ExpertTools(df)

    def answer(self, question, history):
        if not isinstance(question, str) or not question.strip():
            return AgentResult(answer="Saisissez une question pour l’expert.")
        history = self._filtered_history(history)

        if self.ollama_client is None:
            return self._local_answer(question)

        try:
            response = self.ollama_client.chat(
                self._selection_messages(question, history)
            )
        except OllamaTimeoutError:
            return self._local_answer(question, TIMEOUT_REASON)
        except OllamaUnavailableError:
            return self._local_answer(question, UNAVAILABLE_REASON)
        except OllamaResponseError as error:
            return AgentResult(error=str(error) or "Réponse Ollama invalide.")

        try:
            request = json.loads(response)
        except (json.JSONDecodeError, TypeError):
            return AgentResult(error="Réponse Ollama invalide : demande d’outil incorrecte.")
        if not isinstance(request, dict) or "tool" not in request:
            return AgentResult(error="Réponse Ollama invalide : demande d’outil incorrecte.")

        tool_name = request.get("tool")
        arguments = request.get("arguments", {})
        if tool_name is not None and not isinstance(tool_name, str):
            return AgentResult(error="Réponse Ollama invalide : demande d’outil incorrecte.")
        if not isinstance(arguments, dict):
            return AgentResult(error="Arguments d’outil invalides.")

        if tool_name is None:
            return self._direct_answer(question, history)

        if tool_name not in self.expert["allowed_tools"]:
            return AgentResult(error=f"Outil non autorisé pour cet expert : {tool_name}")
        if tool_name in ML_BLOCKED_TOOLS:
            return AgentResult(error=ML_FORM_MESSAGE)

        try:
            tool_result = self.tools.execute(
                tool_name,
                arguments,
                expert_id=self.expert_id,
            )
        except (ValueError, KeyError, TypeError) as error:
            return AgentResult(error=f"Erreur d'exécution de l'outil : {error}")

        return self._explain_result(
            question,
            history,
            tool_name,
            arguments,
            tool_result,
            [{"tool": tool_name, "arguments": arguments}],
        )

    def _selection_messages(self, question, history):
        allowed_tools = ", ".join(self.expert["allowed_tools"])
        system_prompt = (
            f"Vous êtes l’expert « {self.expert['name']} » ({self.expert['description']}). "
            "Choisissez au plus un outil local autorisé pour répondre à la question. "
            "Répondez uniquement avec un objet JSON : "
            '{"tool":"nom","arguments":{}} ou {"tool":null,"arguments":{}}. '
            f"Outils autorisés : {allowed_tools}. "
            "N’exécutez jamais de code arbitraire et ne modifiez pas les données."
        )
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": question})
        return messages

    def _direct_answer(self, question, history):
        messages = [
            {
                "role": "system",
                "content": (
                    "Répondez à la question en vous appuyant uniquement sur le contexte "
                    "fourni. N’inventez pas de chiffres et ne prétendez pas avoir exécuté "
                    "d’outil."
                ),
            }
        ]
        messages.extend(history)
        messages.append({"role": "user", "content": question})
        try:
            answer = self.ollama_client.chat(messages)
        except OllamaTimeoutError:
            return self._local_answer(question, TIMEOUT_REASON)
        except OllamaUnavailableError:
            return self._local_answer(question, UNAVAILABLE_REASON)
        except OllamaResponseError as error:
            return AgentResult(error=str(error) or "Réponse Ollama invalide.")
        return AgentResult(answer=answer)

    def _explain_result(
        self,
        question,
        history,
        tool_name,
        arguments,
        tool_result,
        tool_calls,
    ):
        payload = json.dumps(
            {"tool": tool_name, "arguments": arguments, "result": tool_result},
            ensure_ascii=False,
        )
        messages = [
            {
                "role": "system",
                "content": (
                    "Expliquez les résultats locaux fournis sans inventer de chiffres. "
                    "Distinguez les faits calculés de l’interprétation et ne prétendez pas "
                    "que des données brutes ont été envoyées."
                ),
            }
        ]
        messages.extend(history)
        messages.append({"role": "user", "content": question})
        messages.append({"role": "assistant", "content": payload})
        try:
            answer = self.ollama_client.chat(messages)
        except OllamaTimeoutError:
            return AgentResult(
                answer=self._local_template(
                    TIMEOUT_REASON,
                    tool_name,
                    tool_result,
                ),
                tool_calls=tool_calls,
            )
        except OllamaUnavailableError:
            return AgentResult(
                answer=self._local_template(
                    UNAVAILABLE_REASON,
                    tool_name,
                    tool_result,
                ),
                tool_calls=tool_calls,
            )
        except OllamaResponseError:
            return AgentResult(
                answer=self._local_template(
                    "La réponse d’explication d’Ollama est invalide ; "
                    "résultat local de secours.",
                    tool_name,
                    tool_result,
                ),
                tool_calls=tool_calls,
            )
        return AgentResult(answer=answer, tool_calls=tool_calls)

    @staticmethod
    def _local_template(reason, tool_name, tool_result):
        payload = json.dumps(
            {"tool": tool_name, "result": tool_result},
            ensure_ascii=False,
        )
        return (
            f"{reason} Aucune explication IA n’est fournie.\n\n"
            f"Résultat local : {payload}"
        )

    def _local_answer(self, question, reason=UNAVAILABLE_REASON):
        if self.expert_id == "machine_learning":
            return AgentResult(answer=ML_FORM_MESSAGE)
        tool_name, arguments = local_fallback_tool(self.expert_id, question)
        if tool_name is None:
            return AgentResult(
                answer=(
                    f"{reason} Aucune explication IA n’est fournie et "
                    "aucun outil local n’a été exécuté pour cette question."
                )
            )
        try:
            tool_result = self.tools.execute(
                tool_name,
                arguments,
                expert_id=self.expert_id,
            )
        except (ValueError, KeyError, TypeError) as error:
            return AgentResult(error=f"Erreur d'exécution de l'outil : {error}")
        return AgentResult(
            answer=self._local_template(
                reason,
                tool_name,
                tool_result,
            ),
            tool_calls=[{"tool": tool_name, "arguments": arguments}],
        )

    @staticmethod
    def _filtered_history(history):
        if not isinstance(history, (list, tuple)):
            return []
        filtered = []
        for message in history:
            if not isinstance(message, dict):
                continue
            role = message.get("role")
            content = message.get("content")
            if role not in ("user", "assistant") or not isinstance(content, str):
                continue
            if not content.strip():
                continue
            filtered.append({
                "role": role,
                "content": content[:MAX_HISTORY_CONTENT],
            })
        return filtered[-HISTORY_LIMIT:]
