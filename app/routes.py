from app.controllers.health_controller import health_bp
from app.controllers.model_controller import ml_model_bp

def register_routes(app):
    app.register_blueprint(health_bp)
    app.register_blueprint(ml_model_bp)
