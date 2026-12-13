"""Service health for clients and deployment checks."""

from pathlib import Path

from flask import Blueprint, current_app, jsonify
from sqlalchemy import text

from app.database import db
from app.models.ml_model import MLModel

health_bp = Blueprint("health_bp", __name__)


def _database_ok():
    try:
        db.session.execute(text("SELECT 1"))
        return True
    except Exception:
        current_app.logger.exception("Health check database query failed")
        db.session.rollback()
        return False


def _model_status():
    """Report each registered file as available or missing.

    Uses the file system only; loading every model would make the health
    check as expensive as a prediction.
    """
    status = {}

    for model in MLModel.query.all():
        path = Path(model.model_path) if model.model_path else None
        status[model.name] = (
            "available" if path is not None and path.is_file() else "missing"
        )

    return status


@health_bp.route("/api/health", methods=["GET"])
def health():
    if not _database_ok():
        return jsonify({
            "success": False,
            "message": "Database unavailable",
            "data": {
                "status": "unhealthy",
                "database": "error",
                "models": {},
            },
        }), 503

    return jsonify({
        "success": True,
        "data": {
            "status": "healthy",
            "database": "ok",
            "models": _model_status(),
        },
    }), 200
