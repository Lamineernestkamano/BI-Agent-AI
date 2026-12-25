"""Stockage local d'artefacts sur système de fichiers, confiné sous une racine."""

import os
import re
import tempfile
from pathlib import Path

from biai_core.contracts.artifacts import StoredArtifact

_WORKSPACE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_SEGMENT_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_MAX_KEY_LENGTH = 512
_MAX_SEGMENTS = 16


class LocalArtifactStore:
    """Adaptateur ``ArtifactStore`` écrivant des fichiers sous ``root``."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def write_bytes(self, workspace_id: str, key: str, data: bytes) -> StoredArtifact:
        target = self._resolve(workspace_id, key)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=target.parent, prefix=".tmp-", delete=False
            ) as tmp:
                tmp_path = tmp.name
                tmp.write(data)
            os.replace(tmp_path, target)
            tmp_path = None
        finally:
            if tmp_path is not None:
                try:
                    os.unlink(tmp_path)
                except FileNotFoundError:
                    pass
        return StoredArtifact(workspace_id, key, len(data))

    def read_bytes(self, workspace_id: str, key: str) -> bytes:
        target = self._resolve(workspace_id, key)
        return target.read_bytes()

    def exists(self, workspace_id: str, key: str) -> bool:
        target = self._resolve(workspace_id, key)
        return target.is_file()

    def _resolve(self, workspace_id: str, key: str) -> Path:
        workspace = self._validate_workspace_id(workspace_id)
        segments = self._validate_key(key)
        candidate = self.root.joinpath(workspace, *segments).resolve()
        if not candidate.is_relative_to(self.root):
            raise ValueError("Chemin d'artefact hors de la racine du stockage")
        return candidate

    @staticmethod
    def _validate_workspace_id(workspace_id: str) -> str:
        if not isinstance(workspace_id, str) or not _WORKSPACE_PATTERN.fullmatch(workspace_id):
            raise ValueError("Identifiant d'espace de travail invalide")
        return workspace_id

    @staticmethod
    def _validate_key(key: str) -> list[str]:
        if not isinstance(key, str) or not key or len(key) > _MAX_KEY_LENGTH:
            raise ValueError("Clé d'artefact invalide")
        segments = key.split("/")
        if len(segments) > _MAX_SEGMENTS:
            raise ValueError("Clé d'artefact invalide")
        for segment in segments:
            if not _SEGMENT_PATTERN.fullmatch(segment):
                raise ValueError("Clé d'artefact invalide")
        return segments
