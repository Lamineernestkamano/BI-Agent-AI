import json
import unicodedata
from dataclasses import dataclass, field

try:
    from .ollama_client import (
        OllamaResponseError,
        OllamaTimeoutError,
        OllamaUnavailableError,
    )
except ImportError:
    from ollama_client import (
        OllamaResponseError,
        OllamaTimeoutError,
        OllamaUnavailableError,
    )


UNAVAILABLE_REASON = "Ollama est indisponible : analyse locale de secours."
TIMEOUT_REASON = "Ollama n’a pas répondu à temps : analyse locale de secours."


@dataclass
class AgentResult:
    answer: str = ""
    tool_calls: list = field(default_factory=list)
    error: str = ""


def _normalize_text(text):
    if not isinstance(text, str):
        return ""
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(
        character for character in normalized if not unicodedata.combining(character)
    ).lower()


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
        except OllamaTimeoutError:
            return self._local_answer(question, TIMEOUT_REASON)
        except OllamaUnavailableError:
            return self._local_answer(question, UNAVAILABLE_REASON)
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
        if not isinstance(arguments, dict):
            if tool_name is not None:
                return AgentResult(error="Arguments d'outil invalides.")
            arguments = {}

        plan = self._plan_local_tool(question)
        if plan is not None:
            planned_name, planned_arguments = plan
            if planned_name in ("categorical_summary", "numeric_statistics"):
                if tool_name in (None, "preview", "dataset_summary"):
                    tool_name, arguments = planned_name, planned_arguments
                elif (
                    tool_name == planned_name
                    and arguments.get("column") != planned_arguments.get("column")
                ):
                    tool_name, arguments = planned_name, planned_arguments

        if tool_name is None:
            return self._direct_answer(question)

        if tool_name not in self.registry.tools:
            return AgentResult(error=f"Outil non autorisé demandé : {tool_name}")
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
                ),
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
        except OllamaTimeoutError:
            return AgentResult(
                answer=self._local_template(
                    TIMEOUT_REASON, tool_name, arguments, tool_result
                ),
                tool_calls=tool_calls,
            )
        except OllamaUnavailableError:
            return AgentResult(
                answer=self._local_template(
                    UNAVAILABLE_REASON, tool_name, arguments, tool_result
                ),
                tool_calls=tool_calls,
            )
        except OllamaResponseError as error:
            return AgentResult(
                tool_calls=tool_calls,
                error=str(error),
            )
        return AgentResult(answer=answer, tool_calls=tool_calls)

    def _direct_answer(self, question):
        try:
            answer = self.ollama_client.chat([
                {"role": "system", "content": "Répondez à partir des données disponibles sans inventer de chiffres."},
                {"role": "user", "content": question},
            ])
        except OllamaTimeoutError:
            return self._local_answer(question, TIMEOUT_REASON)
        except OllamaUnavailableError:
            return self._local_answer(question, UNAVAILABLE_REASON)
        except OllamaResponseError as error:
            return AgentResult(error=str(error))
        return AgentResult(answer=answer)

    def _local_answer(self, question, reason):
        plan = self._plan_local_tool(question)
        if plan is None:
            return AgentResult(
                answer=(
                    f"{reason} Aucune explication IA n’est fournie et aucun outil "
                    "local n’a été exécuté pour cette question."
                )
            )
        tool_name, arguments = plan
        try:
            tool_result = self.registry.execute(tool_name, arguments)
        except (ValueError, KeyError):
            if tool_name == "dataset_summary":
                return AgentResult(
                    answer=(
                        f"{reason} Aucune explication IA n’est fournie et aucun outil "
                        "local n’a pu être exécuté pour cette question."
                    )
                )
            tool_name, arguments = "dataset_summary", {}
            try:
                tool_result = self.registry.execute(tool_name, arguments)
            except (ValueError, KeyError):
                return AgentResult(
                    answer=(
                        f"{reason} Aucune explication IA n’est fournie et aucun outil "
                        "local n’a pu être exécuté pour cette question."
                    )
                )
        return AgentResult(
            answer=self._local_template(reason, tool_name, arguments, tool_result),
            tool_calls=[{"tool": tool_name, "arguments": arguments}],
        )

    def _plan_local_tool(self, question):
        if not isinstance(question, str) or not question.strip():
            return None
        normalized = _normalize_text(question)
        df = self.registry.df

        columns = sorted(
            ((str(column), _normalize_text(str(column))) for column in df.columns),
            key=lambda item: len(item[1]),
            reverse=True,
        )
        first_column = next(
            (column for column, normalized_name in columns
             if normalized_name and normalized_name in normalized),
            None,
        )
        numeric_columns = {
            str(column) for column in df.select_dtypes(include="number").columns
        }

        def has_any(*keywords):
            return any(keyword in normalized for keyword in keywords)

        if has_any("doublon", "duplique"):
            return "duplicates", {}
        if has_any("manquant", "valeur nulle", "valeurs nulles", "null", "vide"):
            return "missing_values", {}
        if has_any("aberrant", "aberant", "outlier", "anomalie"):
            return "outliers", {}
        if has_any("type de colonne", "types de colonnes", "type des colonnes"):
            return "column_types", {}
        if first_column is not None and first_column not in numeric_columns:
            if has_any(
                "plus frequente", "plus frequent", "plus frequentes",
                "frequente", "frequence", "effectif", "repartition",
                "modalite", "categorie", "categor",
            ):
                return "categorical_summary", {"column": first_column}
        if first_column is not None and has_any(
            "distribution", "moyenne", "mediane", "ecart", "statisti",
            "dispersion", "quartile", "variance", "minimum", "maximum",
        ):
            if first_column in numeric_columns:
                return "numeric_statistics", {"column": first_column}
            return "categorical_summary", {"column": first_column}
        if has_any(
            "apercu", "premiere ligne", "premieres lignes", "echantillon",
            "montre les lignes", "quelques lignes",
        ):
            return "preview", {"limit": 10}
        if has_any(
            "resume", "general", "profil", "description", "jeu de donnees",
        ):
            return "dataset_summary", {}
        return None

    @staticmethod
    def _local_template(reason, tool_name, arguments, tool_result):
        payload = json.dumps(
            {"tool": tool_name, "arguments": arguments, "result": tool_result},
            ensure_ascii=False,
        )
        return (
            f"{reason} Aucune explication IA n’est fournie.\n\n"
            f"Résultat local : {payload}"
        )
