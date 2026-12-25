import tempfile
import unittest
from pathlib import Path

from alembic.runtime.migration import MigrationContext

from biai_core.adapters.local.metadata import (
    create_metadata_engine,
    downgrade_database,
    upgrade_database,
)


def current_revision(database_url):
    engine = create_metadata_engine(database_url)
    try:
        with engine.connect() as connection:
            return MigrationContext.configure(connection).get_current_revision()
    finally:
        engine.dispose()


class TestMetadataMigrations(unittest.TestCase):
    def test_upgrade_downgrade_and_idempotence_on_fresh_sqlite(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "nested" / "metadata.db"
            url = f"sqlite:///{db_path.as_posix()}"
            upgrade_database(url)
            self.assertEqual(current_revision(url), "0001_baseline")
            upgrade_database(url)
            self.assertEqual(current_revision(url), "0001_baseline")
            downgrade_database(url, "base")
            self.assertIsNone(current_revision(url))
            upgrade_database(url)
            self.assertEqual(current_revision(url), "0001_baseline")
            self.assertTrue(db_path.is_file())

    def test_non_sqlite_url_is_rejected_without_leaking_credentials(self):
        url = "postgresql+psycopg://user:secret@db.example/app"
        for action in (create_metadata_engine, upgrade_database, downgrade_database):
            with self.subTest(action=action.__name__), self.assertRaises(ValueError) as context:
                action(url)
            self.assertNotIn("secret", str(context.exception))

    def test_sqlite_foreign_keys_are_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            url = f"sqlite:///{(Path(tmp) / 'metadata.db').as_posix()}"
            engine = create_metadata_engine(url)
            try:
                with engine.connect() as connection:
                    self.assertEqual(connection.exec_driver_sql("PRAGMA foreign_keys").scalar(), 1)
            finally:
                engine.dispose()
