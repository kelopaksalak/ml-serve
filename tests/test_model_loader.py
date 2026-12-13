import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import joblib
from sklearn.linear_model import LinearRegression

from app.utils import model_loader
from app.utils.model_loader import (
    clear_model_cache,
    expected_feature_count,
    load_model,
    predict,
)


class ModelLoaderTests(unittest.TestCase):
    def setUp(self):
        clear_model_cache()
        self.addCleanup(clear_model_cache)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.model = LinearRegression().fit(
            [[1, 2], [3, 4], [5, 6]],
            [3, 7, 11],
        )

    def test_loads_joblib_model_and_reports_framework(self):
        path = self.directory / "demo.joblib"
        joblib.dump(self.model, path)

        model, framework = load_model(path)
        result = predict(model, framework, [2, 3])

        self.assertEqual(framework, "scikit-learn")
        self.assertIsInstance(result, float)
        self.assertAlmostEqual(result, 5.0)

    def test_loads_pickle_model_and_reports_framework(self):
        path = self.directory / "demo.pkl"
        joblib.dump(self.model, path)

        _, framework = load_model(path)

        self.assertEqual(framework, "scikit-learn")

    def test_rejects_unknown_extension(self):
        path = self.directory / "demo.txt"
        path.write_text("not a model", encoding="utf-8")

        with self.assertRaises(ValueError):
            load_model(path)

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_model(self.directory / "missing.pkl")

    def test_reuses_model_loaded_from_unchanged_file(self):
        path = self.directory / "cached.pkl"
        joblib.dump(self.model, path)

        first, _ = load_model(path)
        second, _ = load_model(path)

        self.assertIs(first, second)

    def test_reloads_model_when_file_changes(self):
        path = self.directory / "changing.pkl"
        joblib.dump(self.model, path)
        first, _ = load_model(path)

        replacement = LinearRegression().fit([[1], [2]], [10, 20])
        joblib.dump(replacement, path)
        second, _ = load_model(path)

        self.assertIsNot(first, second)
        self.assertAlmostEqual(second.predict([[3]])[0], 30.0)

    def test_clearing_cache_forces_reload(self):
        path = self.directory / "clearable.pkl"
        joblib.dump(self.model, path)
        first, _ = load_model(path)

        clear_model_cache()
        second, _ = load_model(path)

        self.assertIsNot(first, second)

    def test_feature_count_for_sklearn(self):
        self.assertEqual(
            expected_feature_count(self.model, "scikit-learn"),
            2,
        )

    def test_dispatches_each_extension_to_its_loader(self):
        cases = {
            "model.pkl": "_load_joblib_model",
            "model.joblib": "_load_joblib_model",
            "model.pt": "_load_pytorch_model",
            "model.pth": "_load_pytorch_model",
            "model.h5": "_load_tensorflow_model",
            "model.keras": "_load_tensorflow_model",
            "model.onnx": "_load_onnx_model",
        }

        for filename, loader_name in cases.items():
            path = self.directory / filename
            path.write_bytes(b"placeholder")
            sentinel = object()

            with self.subTest(filename=filename), patch.object(
                model_loader, loader_name, return_value=(sentinel, "framework"),
            ) as loader:
                loaded, framework = load_model(path)

            loader.assert_called_once_with(path.resolve())
            self.assertIs(loaded, sentinel)
            self.assertEqual(framework, "framework")

    @unittest.skipUnless(
        importlib.util.find_spec("xgboost"),
        "xgboost is not installed",
    )
    def test_loads_xgboost_model_and_reports_framework(self):
        import xgboost

        path = self.directory / "boosted.pkl"
        model = xgboost.XGBRegressor(n_estimators=2, max_depth=1)
        model.fit([[1, 2], [3, 4], [5, 6]], [3, 7, 11])
        joblib.dump(model, path)

        loaded, framework = load_model(path)

        self.assertEqual(framework, "xgboost")
        self.assertEqual(expected_feature_count(loaded, framework), 2)
        self.assertIsInstance(predict(loaded, framework, [2, 3]), float)

    @unittest.skipUnless(
        importlib.util.find_spec("tensorflow"),
        "tensorflow is not installed",
    )
    def test_loads_keras_model_and_predicts(self):
        import tensorflow as tf

        path = self.directory / "keras_model.keras"
        model = tf.keras.Sequential([
            tf.keras.layers.Input(shape=(2,)),
            tf.keras.layers.Dense(
                1,
                use_bias=False,
                kernel_initializer="ones",
            ),
        ])
        model.save(str(path))

        loaded, framework = load_model(path)

        self.assertEqual(framework, "tensorflow")
        self.assertEqual(expected_feature_count(loaded, framework), 2)
        self.assertAlmostEqual(predict(loaded, framework, [2.0, 3.0]), 5.0, places=4)

    @unittest.skipUnless(
        importlib.util.find_spec("onnx")
        and importlib.util.find_spec("onnxruntime"),
        "onnx and onnxruntime are required",
    )
    def test_loads_onnx_model_and_predicts(self):
        import onnx
        from onnx import TensorProto, helper

        path = self.directory / "double.onnx"
        doubled = helper.make_tensor("two", TensorProto.FLOAT, [], [2.0])
        graph = helper.make_graph(
            [helper.make_node("Mul", ["x", "two"], ["out"])],
            "double",
            [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 2])],
            [helper.make_tensor_value_info("out", TensorProto.FLOAT, [1, 2])],
            [doubled],
        )
        model = helper.make_model(
            graph,
            opset_imports=[helper.make_opsetid("", 17)],
        )
        onnx.save(model, str(path))

        loaded, framework = load_model(path)

        self.assertEqual(framework, "onnx")
        self.assertEqual(expected_feature_count(loaded, framework), 2)
        self.assertEqual(predict(loaded, framework, [2.0, 3.0]), [4.0, 6.0])

    @unittest.skipUnless(
        importlib.util.find_spec("torch"),
        "torch is not installed",
    )
    def test_loads_torchscript_model_and_predicts(self):
        import torch

        class AddOne(torch.nn.Module):
            def forward(self, x):
                return x.sum(dim=1, keepdim=True) + 1

        scripted = torch.jit.trace(AddOne(), torch.zeros(1, 2))
        path = self.directory / "demo.pt"
        scripted.save(str(path))

        model, framework = load_model(path)
        result = predict(model, framework, [2, 3])

        self.assertEqual(framework, "pytorch")
        self.assertAlmostEqual(result, 6.0)

    @unittest.skipUnless(
        importlib.util.find_spec("torch"),
        "torch is not installed",
    )
    def test_feature_count_is_unknown_for_torchscript(self):
        import torch

        scripted = torch.jit.trace(
            torch.nn.Identity(),
            torch.zeros(1, 2),
        )
        path = self.directory / "identity.pt"
        scripted.save(str(path))

        model, framework = load_model(path)

        self.assertIsNone(expected_feature_count(model, framework))