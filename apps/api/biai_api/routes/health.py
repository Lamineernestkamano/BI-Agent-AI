"""Route de santé locale, sans détail interne dans les réponses d'échec."""

from typing import Any, Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

router = APIRouter()


class HealthResponse(BaseModel):
    status: Literal["ok", "error"]
    checks: dict[str, Literal["ok", "error"]]


def _metadata_ok(engine: Any) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1")).scalar()
        return True
    except Exception:
        # Détail volontairement ignoré : jamais journalisé ni renvoyé au client.
        return False


def _artifacts_ok(artifacts_dir: Any) -> bool:
    try:
        return artifacts_dir.is_dir()
    except Exception:
        return False


@router.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}})
def health(request: Request) -> HealthResponse | JSONResponse:
    """Vérifie le moteur de métadonnées et le répertoire d'artefacts à chaque requête."""
    try:
        artifacts_dir = request.app.state.settings.artifacts_dir
    except Exception:
        artifacts_dir = None
    try:
        engine = request.app.state.metadata_engine
    except Exception:
        engine = None

    metadata_ok = _metadata_ok(engine) if engine is not None else False
    artifacts_ok = _artifacts_ok(artifacts_dir) if artifacts_dir is not None else False
    checks: dict[str, Literal["ok", "error"]] = {
        "metadata": "ok" if metadata_ok else "error",
        "artifacts": "ok" if artifacts_ok else "error",
    }
    if metadata_ok and artifacts_ok:
        return HealthResponse(status="ok", checks=checks)
    payload = HealthResponse(status="error", checks=checks)
    return JSONResponse(status_code=503, content=payload.model_dump())
