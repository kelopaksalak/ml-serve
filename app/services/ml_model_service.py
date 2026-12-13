import json
from pathlib import Path

from sklearn.base import is_regressor
from flask import current_app
from sqlalchemy.exc import IntegrityError

from app.database import db
from app.models.ml_model import MLModel
from app.utils.model_loader import (
    SUPPORTED_EXTENSIONS,
    expected_feature_count,
    load_model,
    predict as run_prediction,
)


class MlModelService:
    MODELS_DIR = (
        Path(__file__).resolve().parents[2] / "ml_models"
    )

    def get_all(self):
        return MLModel.query.all()

    def get_by_id(self, id):
        return db.session.get(MLModel, id)

    def create(self, data):
        if MLModel.query.filter_by(name=data["name"]).first():
            return None, "Model already registered"

        model_path, error = self._find_model_file(data["name"])

        if error:
            return None, error

        try:
            ml, framework = load_model(model_path)
        except Exception:
            current_app.logger.exception("Model loading failed")
            return None, "Could not load model file"

        features = getattr(ml, "feature_names_in_", None)
        feature_names = (
            [str(name) for name in features]
            if features is not None
            else []
        )

        if framework in {"scikit-learn", "xgboost"}:
            detected_type = (
                "regressor" if is_regressor(ml) else "classifier"
            )
        else:
            detected_type = "unknown"

        model = MLModel(
            name=data["name"],
            description=data.get("description", ""),
            model_type=data.get("model_type") or detected_type,
            features=json.dumps(feature_names),
            model_path=str(model_path),
            framework=framework,
        )

        db.session.add(model)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return None, "Could not register model; check model name"

        return model, None

    def predict(self, id, features):
        model = self.get_by_id(id)

        if model is None:
            return None, "Model not found"

        try:
            ml, framework = load_model(model.model_path)
        except Exception:
            current_app.logger.exception("Model loading failed")
            return None, "Could not load model file"

        expected_count = expected_feature_count(ml, framework)

        if (
            expected_count is not None
            and len(features) != expected_count
        ):
            return None, (
                f"Expected {expected_count} features, "
                f"received {len(features)}"
            )

        try:
            result = run_prediction(ml, framework, features)
            return {"prediction": result}, None
        except Exception:
            current_app.logger.exception("Prediction failed")
            return None, "Prediction failed; check model and features"

    def _find_model_file(self, name):
        matches = [
            (self.MODELS_DIR / f"{name}{extension}").resolve()
            for extension in SUPPORTED_EXTENSIONS
            if (self.MODELS_DIR / f"{name}{extension}").is_file()
        ]

        if any(
            path.parent != self.MODELS_DIR.resolve()
            for path in matches
        ):
            return None, "Invalid model name"

        if not matches:
            return None, "Model file not found in ml_models/"

        if len(matches) > 1:
            return None, (
                "Multiple model files found for this name; "
                "keep exactly one"
            )

        return matches[0], None