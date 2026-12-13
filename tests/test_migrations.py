import sqlite3
import tempfile
import unittest
from pathlib import Path

from flask_migrate import upgrade

from app import create_app, db

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "test.db"

    def make_app(self, create_tables=False):
        app = create_app('default', {
            'TESTING': True,
            'SQLALCHEMY_DATABASE_URI': f'sqlite:///{self.database.as_posix()}',
            'CREATE_TABLES': create_tables,
        })
        self.addCleanup(self._dispose, app)
        return app

    def _dispose(self, app):
        with app.app_context():
            db.session.remove()
            db.engine.dispose()

    def columns(self):
        connection = sqlite3.connect(self.database)
        try:
            return {
                row[1]
                for row in connection.execute(
                    "PRAGMA table_info(ml_models)"
                )
            }
        finally:
            connection.close()

    def create_legacy_table(self):
        connection = sqlite3.connect(self.database)
        try:
            connection.execute(
                "CREATE TABLE ml_models ("
                "id INTEGER PRIMARY KEY, "
                "name VARCHAR(100) NOT NULL UNIQUE, "
                "description TEXT, model_type VARCHAR(100), "
                "features TEXT, model_path VARCHAR(255), "
                "created_at DATETIME, updated_at DATETIME)"
            )
            connection.commit()
        finally:
            connection.close()

    def test_upgrade_creates_schema_on_empty_database(self):
        app = self.make_app()

        with app.app_context():
            upgrade(directory=str(MIGRATIONS))

        self.assertEqual(
            self.columns(),
            {
                'id', 'name', 'description', 'model_type', 'framework',
                'features', 'model_path', 'created_at', 'updated_at',
            },
        )

    def test_upgrade_adds_framework_to_legacy_database(self):
        self.create_legacy_table()
        app = self.make_app()

        with app.app_context():
            upgrade(directory=str(MIGRATIONS))

        self.assertIn('framework', self.columns())

    def test_upgrade_is_safe_when_schema_is_already_current(self):
        current = self.make_app(create_tables=True)
        self._dispose(current)
        app = self.make_app()

        with app.app_context():
            upgrade(directory=str(MIGRATIONS))

        self.assertIn('framework', self.columns())


if __name__ == '__main__':
    unittest.main()
