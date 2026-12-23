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
HISTORY_LIMIT = 6
MAX_HISTORY_CONTENT = 500
MAX_EXPLANATION_CHARS = 900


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


def bounded_history(history, limit=HISTORY_LIMIT, max_content=MAX_HISTORY_CONTENT):
    if not isinstance(history, (list, tuple)) or limit <= 0:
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
            "content": content[:max_content],
        })
    return filtered[-limit:]


def _format_bound(value):
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def _limited_values(values, limit=3):
    if not isinstance(values, (list, tuple)) or not values:
        return ""
    shown = ", ".join(
        json.dumps(item, ensure_ascii=False) for item in values[:limit]
    )
    if len(values) > limit:
        shown += ", …"
    return shown


def _outlier_entries(tool_result):
    entries = []
    if not isinstance(tool_result, dict):
        return entries
    outliers = tool_result.get("outliers")
    if isinstance(outliers, list):
        for item in outliers:
            if not isinstance(item, dict):
                continue
            entries.append({
                "column": str(item.get("column", "?")),
                "count": item.get("outlier_count", 0),
                "lower": item.get("lower_limit"),
                "upper": item.get("upper_limit"),
                "samples": item.get("outlier_values"),
                "sample_label": "outlier_values",
            })
    columns = tool_result.get("columns")
    if isinstance(columns, dict):
        for name, detail in columns.items():
            if not isinstance(detail, dict):
                continue
            entries.append({
                "column": str(name),
                "count": detail.get("outlier_count", 0),
                "lower": detail.get("lower_bound"),
                "upper": detail.get("upper_bound"),
                "samples": detail.get("row_indices"),
                "sample_label": "row_indices",
            })
    return entries


def format_outlier_summary(tool_result, max_chars=MAX_EXPLANATION_CHARS):
    entries = _outlier_entries(tool_result)
    header = "Valeurs aberrantes (outils locaux, seuils de Tukey) :"
    if not entries:
        return f"{header}\n- Aucune valeur aberrante détectée."

    def render(sample_limit, include_bounds):
        lines = [header]
        for entry in entries:
            line = f"- {entry['column']}: outlier_count={entry['count']}"
            if include_bounds:
                line += (
                    f", bornes=[{_format_bound(entry['lower'])}, "
                    f"{_format_bound(entry['upper'])}]"
                )
            if sample_limit:
                samples = _limited_values(entry["samples"], sample_limit)
                if samples:
                    line += f", {entry['sample_label']}=[{samples}]"
            lines.append(line)
        return "\n".join(lines)

    for include_bounds in (True, False):
        for sample_limit in (3, 2, 1, 0):
            candidate = render(sample_limit, include_bounds)
            if len(candidate) <= max_chars:
                return candidate

    lines = [header]
    for entry in entries:
        line = f"- {entry['column']}: outlier_count={entry['count']}"
        if len("\n".join(lines + [line])) > max_chars:
            break
        lines.append(line)
    if len(lines) == 1:
        return header[:max_chars]
    return "\n".join(lines)


def format_explanation_payload(tool_name, arguments, tool_result):
    if tool_name == "outliers":
        return format_outlier_summary(tool_result)
    serialized = json.dumps(
        {"tool": tool_name, "arguments": arguments, "result": tool_result},
        ensure_ascii=False,
    )
    if len(serialized) <= MAX_EXPLANATION_CHARS:
        return serialized
    return serialized[:MAX_EXPLANATION_CHARS - 1] + "…"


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
        messages.extend(bounded_history(history))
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
                "content": format_explanation_payload(
                    tool_name, arguments, tool_result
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
        if tool_name == "outliers":
            payload = format_outlier_summary(tool_result)
        else:
            payload = json.dumps(
                {"tool": tool_name, "arguments": arguments, "result": tool_result},
                ensure_ascii=False,
            )
        return (
            f"{reason} Aucune explication IA n’est fournie.\n\n"
            f"Résultat local : {payload}"
        )
