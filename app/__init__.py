import os

from flask import Flask
from flask_migrate import Migrate

from app.database import db
from config import config

migrate = Migrate()


def create_app(config_name=None, config_overrides=None):
    config_name = config_name or os.environ.get('FLASK_ENV', 'default')
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    if config_overrides:
        app.config.update(config_overrides)

    db.init_app(app)
    migrate.init_app(app, db)

    if app.config.get('CREATE_TABLES', True):
        with app.app_context():
            from app.models import MLModel
            db.create_all()

    from app.errors import register_error_handlers
    register_error_handlers(app)

    from app.routes import register_routes
    register_routes(app)

    from app.websocket import register_websocket
    register_websocket(app)

    from app.cors import register_cors
    register_cors(app)

    from app.openapi import register_swagger
    register_swagger(app)

    return app
