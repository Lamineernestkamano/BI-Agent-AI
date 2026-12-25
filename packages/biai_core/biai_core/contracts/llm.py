"""Contrat minimal d'un fournisseur de complétion conversationnelle."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMProvider(Protocol):
    def chat(self, messages: list[dict[str, str]]) -> str:
        """Retourne la réponse textuelle du modèle pour la conversation fournie."""
        ...
