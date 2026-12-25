"""Réglages locaux du cœur BI Agent AI, surchargeables via l'environnement BIAI_*."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration locale par défaut : stockage sur disque et API sur la boucle locale."""

    model_config = SettingsConfigDict(env_prefix="BIAI_")

    data_dir: Path = Path.home() / ".bi-agent-ai"
    database_url: str | None = None
    api_host: str = "127.0.0.1"
    api_port: int = 8000

    @property
    def artifacts_dir(self) -> Path:
        """Répertoire racine des artefacts, sous le répertoire de données."""
        return self.data_dir / "artifacts"

    @property
    def resolved_database_url(self) -> str:
        """URL SQLite explicite ou dérivée du répertoire de données."""
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'metadata.db').as_posix()}"
