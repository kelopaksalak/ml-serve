import importlib.util
import tempfile
import unittest
from pathlib import Path

import joblib
from sklearn.linear_model import LinearRegression

from app.utils.model_loader import (
    expected_feature_count,
    load_model,
    predict,
)


class ModelLoaderTests(unittest.TestCase):
    def setUp(self):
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

    def test_feature_count_for_sklearn(self):
        self.assertEqual(
            expected_feature_count(self.model, "scikit-learn"),
            2,
        )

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