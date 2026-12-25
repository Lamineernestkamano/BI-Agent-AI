"""Application FastAPI locale de BI Agent AI."""

from contextlib import asynccontextmanager
from typing import AsyncIterator

import uvicorn
from fastapi import FastAPI

from biai_api.routes.health import router as health_router
from biai_core.adapters.local.artifacts import LocalArtifactStore
from biai_core.adapters.local.metadata import create_metadata_engine, upgrade_database
from biai_core.settings import Settings


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    upgrade_database(settings.resolved_database_url)
    engine = create_metadata_engine(settings.resolved_database_url)
    try:
        settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
        app.state.metadata_engine = engine
        app.state.artifact_store = LocalArtifactStore(settings.artifacts_dir)
        yield
    finally:
        engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construit l'application avec ses réglages, sans démarrer le serveur."""
    resolved_settings = settings if settings is not None else Settings()
    app = FastAPI(title="BI Agent AI API", lifespan=_lifespan)
    app.state.settings = resolved_settings
    app.include_router(health_router, prefix="/api/v1")
    return app


def run(settings: Settings | None = None) -> None:
    """Lance le serveur Uvicorn sur l'hôte et le port configurés."""
    resolved_settings = settings if settings is not None else Settings()
    uvicorn.run(
        create_app(resolved_settings),
        host=resolved_settings.api_host,
        port=resolved_settings.api_port,
    )


app = create_app()
