import os

from flask import Flask
from sqlalchemy import inspect, text

from app.database import db
from config import config


def _add_missing_framework_column():
    """Add ml_models.framework to databases created before it existed."""
    inspector = inspect(db.engine)

    if 'ml_models' not in inspector.get_table_names():
        return

    columns = {
        column['name']
        for column in inspector.get_columns('ml_models')
    }

    if 'framework' in columns:
        return

    with db.engine.begin() as connection:
        connection.execute(text(
            "ALTER TABLE ml_models ADD COLUMN framework VARCHAR(50) "
            "NOT NULL DEFAULT 'scikit-learn'"
        ))


def create_app(config_name=None, config_overrides=None):
    config_name = config_name or os.environ.get('FLASK_ENV', 'default')
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    if config_overrides:
        app.config.update(config_overrides)

    db.init_app(app)

    with app.app_context():
        from app.models import MLModel
        db.create_all()
        _add_missing_framework_column()

    from app.routes import register_routes
    register_routes(app)

    from app.websocket import register_websocket
    register_websocket(app)

    from app.openapi import register_swagger
    register_swagger(app)

    return app
