from datetime import datetime
from app.database import db

class MLModel(db.Model):
    __tablename__ = 'ml_models'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    model_type = db.Column(db.String(100))
    framework = db.Column(
        db.String(50),
        nullable=False,
        default="scikit-learn",
    )
    features = db.Column(db.Text)
    model_path = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
