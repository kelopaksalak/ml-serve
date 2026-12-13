import threading
from pathlib import Path

SUPPORTED_EXTENSIONS = (
    ".pkl",
    ".joblib",
    ".pt",
    ".pth",
    ".h5",
    ".keras",
    ".onnx",
)

SKLEARN_FRAMEWORKS = {"scikit-learn", "xgboost"}

_MODEL_CACHE = {}
_CACHE_LOCK = threading.Lock()


def clear_model_cache():
    """Drop every cached model, so the next load reads from disk."""
    with _CACHE_LOCK:
        _MODEL_CACHE.clear()


def load_model(model_path):
    """
    Load a trusted model file.

    Returns:
        (model, framework)

    Files are deserialised once and reused for later calls, so prediction
    does not pay the load cost per request.

    PyTorch files must be TorchScript exports.
    XGBoost files must contain an sklearn-compatible estimator.
    """
    path = Path(model_path).resolve()

    if not path.is_file():
        raise FileNotFoundError(f"Model file not found: {path.name}")

    extension = path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported model format: {extension}")

    stat = path.stat()
    signature = (stat.st_mtime_ns, stat.st_size)
    key = str(path)

    with _CACHE_LOCK:
        cached = _MODEL_CACHE.get(key)

    if cached is not None and cached[0] == signature:
        return cached[1], cached[2]

    try:
        model, framework = _load(path, extension)
    except ImportError as error:
        raise RuntimeError(
            f"A dependency required to load {path.name} "
            f"is missing: {error}"
        ) from error

    with _CACHE_LOCK:
        _MODEL_CACHE[key] = (signature, model, framework)

    return model, framework


def _load(path, extension):
    if extension in {".pkl", ".joblib"}:
        return _load_joblib_model(path)
    if extension in {".pt", ".pth"}:
        return _load_pytorch_model(path)
    if extension in {".h5", ".keras"}:
        return _load_tensorflow_model(path)
    if extension == ".onnx":
        return _load_onnx_model(path)

    raise ValueError(f"Unsupported model format: {extension}")


def predict(model, framework, features):
    """Run one sample through a loaded model and return a JSON-safe value."""
    if framework in SKLEARN_FRAMEWORKS:
        prediction = model.predict([features])
        return _to_python(prediction[0])

    if framework == "pytorch":
        import torch

        tensor = torch.tensor([features], dtype=torch.float32)
        with torch.no_grad():
            prediction = model(tensor)
        return _to_python(prediction[0])

    if framework == "tensorflow":
        import numpy as np

        prediction = model.predict(
            np.array([features]),
            verbose=0,
        )
        return _to_python(prediction[0])

    if framework == "onnx":
        import numpy as np

        input_name = model.get_inputs()[0].name
        prediction = model.run(
            None,
            {input_name: np.array([features], dtype=np.float32)},
        )[0]
        return _to_python(prediction[0])

    raise ValueError(f"Unsupported framework: {framework}")


def expected_feature_count(model, framework):
    """Return the expected input count when the model exposes it."""
    if framework in SKLEARN_FRAMEWORKS:
        return getattr(model, "n_features_in_", None)

    if framework == "tensorflow":
        return _last_dimension(getattr(model, "input_shape", None))

    if framework == "onnx":
        return _last_dimension(model.get_inputs()[0].shape)

    return None


def _to_python(value):
    if hasattr(value, "tolist"):
        value = value.tolist()

    if isinstance(value, list) and len(value) == 1:
        return value[0]

    return value


def _last_dimension(shape):
    if not shape:
        return None

    last = shape[-1]

    if isinstance(last, int):
        return last

    return None


def _load_joblib_model(path):
    import joblib

    model = joblib.load(path)

    if not callable(getattr(model, "predict", None)):
        raise ValueError(
            "The saved model must provide a predict() method."
        )

    is_xgboost = any(
        cls.__module__.startswith("xgboost")
        for cls in type(model).__mro__
    )

    framework = "xgboost" if is_xgboost else "scikit-learn"

    return model, framework


def _load_pytorch_model(path):
    import torch

    try:
        model = torch.jit.load(
            str(path),
            map_location="cpu",
        )
    except (RuntimeError, ValueError) as error:
        raise ValueError(
            "Expected a TorchScript export. Weights-only checkpoints "
            "require the original model architecture and are not "
            "supported."
        ) from error

    model.eval()

    return model, "pytorch"


def _load_tensorflow_model(path):
    import tensorflow as tf

    model = tf.keras.models.load_model(
        str(path),
        compile=False,
        safe_mode=True,
    )

    return model, "tensorflow"


def _load_onnx_model(path):
    import onnxruntime as ort

    model = ort.InferenceSession(
        str(path),
        providers=["CPUExecutionProvider"],
    )

    return model, "onnx"