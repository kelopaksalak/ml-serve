"""JSON error responses for API clients, HTML unchanged elsewhere."""

from flask import jsonify, request


def _is_api_request():
    return request.path.startswith("/api/")


def _error(message, status):
    return jsonify({"success": False, "message": message}), status


def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found(error):
        if not _is_api_request():
            return error
        return _error("Not found", 404)

    @app.errorhandler(405)
    def method_not_allowed(error):
        if not _is_api_request():
            return error
        return _error("Method not allowed", 405)

    @app.errorhandler(500)
    def internal_error(error):
        if not _is_api_request():
            return error
        return _error("Internal server error", 500)
