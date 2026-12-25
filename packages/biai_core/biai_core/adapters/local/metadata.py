"""Moteur SQLite de métadonnées et exécution des migrations Alembic."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event, make_url

_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "db" / "migrations"
_INVALID_URL_MESSAGE = "URL de base de données invalide : SQLite requis"


def _validate_sqlite_url(database_url: str):
    if not isinstance(database_url, str):
        raise ValueError(_INVALID_URL_MESSAGE) from None
    try:
        url = make_url(database_url)
        backend = url.get_backend_name()
    except Exception:
        raise ValueError(_INVALID_URL_MESSAGE) from None
    if backend != "sqlite":
        raise ValueError(_INVALID_URL_MESSAGE) from None
    return url


def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def create_metadata_engine(database_url: str) -> Engine:
    """Crée un moteur SQLite validé, avec clés étrangères activées."""
    url = _validate_sqlite_url(database_url)
    database = url.database
    if database and database != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
    )
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine


def _run_migrations(database_url: str, revision: str, downgrade: bool) -> None:
    engine = create_metadata_engine(database_url)
    try:
        config = Config()
        config.set_main_option("script_location", str(_MIGRATIONS_DIR))
        config.attributes["engine"] = engine
        if downgrade:
            command.downgrade(config, revision)
        else:
            command.upgrade(config, revision)
    finally:
        engine.dispose()


def upgrade_database(database_url: str, revision: str = "head") -> None:
    """Applique les migrations SQLite jusqu'à ``revision``."""
    _run_migrations(database_url, revision, downgrade=False)


def downgrade_database(database_url: str, revision: str = "base") -> None:
    """Rétrograde les migrations SQLite jusqu'à ``revision``."""
    _run_migrations(database_url, revision, downgrade=True)
