"""Cross-origin access for browser clients such as a Unity WebGL build."""

from flask_cors import CORS


def _parse_origins(value):
    if not value:
        return None

    if isinstance(value, (list, tuple)):
        return list(value) or None

    value = value.strip()

    if value == "*":
        return "*"

    origins = [origin.strip() for origin in value.split(",") if origin.strip()]

    return origins or None


def register_cors(app):
    origins = _parse_origins(app.config.get("CORS_ORIGINS"))

    if origins:
        CORS(app, resources={r"/api/*": {"origins": origins}})
