from datetime import datetime, timezone

from app.database import db


def utcnow():
    return datetime.now(timezone.utc)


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
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
    )
