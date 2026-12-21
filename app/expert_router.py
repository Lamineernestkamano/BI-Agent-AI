"""Validated routing for specialist experts."""

import json

try:
    from .expert_registry import EXPERTS
except ImportError:
    from expert_registry import EXPERTS


def validate_routing_json(response, registry=None):
    """Validate an Ollama routing response and return its allowed expert ID."""
    registry = EXPERTS if registry is None else registry

    if isinstance(response, dict):
        routing = response
    elif isinstance(response, str):
        try:
            routing = json.loads(response)
        except (json.JSONDecodeError, TypeError):
            return None
    else:
        return None

    if not isinstance(routing, dict):
        return None

    expert_id = routing.get("expert_id")
    if expert_id is None:
        expert_id = routing.get("expert")
    if not isinstance(expert_id, str) or expert_id not in registry:
        return None
    return expert_id


class ExpertRouter:
    def __init__(self, ollama_client=None, registry=None):
        self.ollama_client = ollama_client
        self.registry = EXPERTS if registry is None else registry

    def route(self, question, manual_expert=None):
        if manual_expert is not None:
            if isinstance(manual_expert, str) and manual_expert in self.registry:
                return {
                    "expert_id": manual_expert,
                    "source": "manual",
                    "reason": "Expert selected manually.",
                }
            return {
                "expert_id": None,
                "source": "manual",
                "reason": "Manual expert selection is not allowed.",
                "suggestions": list(self.registry),
            }

        if self.ollama_client is not None:
            expert_ids = ", ".join(self.registry)
            messages = [
                {
                    "role": "system",
                    "content": (
                        "Route the question to exactly one allowed expert. Reply only "
                        'with JSON: {"expert_id":"<id>","reason":"<short reason>"}. '
                        f"Allowed expert IDs: {expert_ids}. "
                        "Do not route outside this list."
                    ),
                },
                {"role": "user", "content": question},
            ]
            try:
                response = self.ollama_client.chat(messages)
            except Exception:
                response = None

            expert_id = validate_routing_json(response, self.registry)
            if expert_id is not None:
                return {
                    "expert_id": expert_id,
                    "source": "ollama",
                    "reason": (
                        response.get("reason")
                        if isinstance(response, dict)
                        else _routing_reason(response)
                    ),
                }

        return {
            "expert_id": None,
            "source": "manual",
            "reason": "Ollama routing is unavailable or invalid; choose an expert manually.",
            "suggestions": list(self.registry),
        }


def _routing_reason(response):
    if not isinstance(response, str):
        return None
    try:
        routing = json.loads(response)
    except (json.JSONDecodeError, TypeError):
        return None
    reason = routing.get("reason")
    return reason if isinstance(reason, str) else None


def route_expert(question, ollama_client=None, manual_expert=None, registry=None):
    """Convenience function for expert routing."""
    return ExpertRouter(ollama_client, registry).route(
        question,
        manual_expert=manual_expert,
    )
