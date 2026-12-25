"""Contrats de stockage d'artefacts binaires par espace de travail."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class StoredArtifact:
    workspace_id: str
    key: str
    size_bytes: int


@runtime_checkable
class ArtifactStore(Protocol):
    def write_bytes(self, workspace_id: str, key: str, data: bytes) -> StoredArtifact:
        """Écrit les octets sous la clé donnée dans l'espace de travail et retourne le descripteur."""
        ...

    def read_bytes(self, workspace_id: str, key: str) -> bytes:
        """Retourne les octets stockés sous la clé donnée dans l'espace de travail."""
        ...

    def exists(self, workspace_id: str, key: str) -> bool:
        """Indique si un artefact existe pour la clé donnée dans l'espace de travail."""
        ...
