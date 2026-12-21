import unittest

import pandas as pd

from app.ml_tools import (
    predict_supervised_model,
    train_supervised_model,
    validate_supervised_task,
)


class TestMlTools(unittest.TestCase):
    def test_classification_validation_and_training(self):
        df = pd.DataFrame(
            {
                "group": ["a", "b"] * 50,
                "value": list(range(100)),
                "target": [0, 1] * 50,
            }
        )

        validation = validate_supervised_task(df, "target", ["group", "value"], "classification")
        self.assertTrue(validation["valid"])

        result = train_supervised_model(
            df, "target", ["group", "value"], "classification", test_size=0.2
        )

        self.assertIn("accuracy", result["metrics"])
        self.assertIn("confusion_matrix", result["metrics"])
        self.assertEqual(result["seed"], 42)
        self.assertEqual(result["test_size"], 0.2)

    def test_regression_training(self):
        df = pd.DataFrame(
            {
                "category": ["a", "b", "c", "d"] * 25,
                "x": list(range(100)),
                "y": [float(value * 2) for value in range(100)],
            }
        )

        result = train_supervised_model(df, "y", ["category", "x"], "regression")

        self.assertIn("mae", result["metrics"])
        self.assertIn("rmse", result["metrics"])
        self.assertIn("r2", result["metrics"])

    def test_invalid_target_is_refused(self):
        df = pd.DataFrame({"x": range(100), "y": range(100)})

        with self.assertRaises(ValueError):
            validate_supervised_task(df, "missing", ["x"], "regression")

    def test_rare_class_is_refused(self):
        df = pd.DataFrame(
            {"x": range(100), "target": ["common"] * 99 + ["rare"]}
        )

        with self.assertRaises(ValueError):
            validate_supervised_task(df, "target", ["x"], "classification")

    def test_small_dataset_is_refused(self):
        df = pd.DataFrame({"x": range(30), "target": [0, 1] * 15})

        with self.assertRaises(ValueError):
            validate_supervised_task(df, "target", ["x"], "classification")

    def test_leakage_is_warned(self):
        df = pd.DataFrame(
            {
                "target_copy": range(100),
                "target": [0, 1] * 50,
                "x": range(100),
            }
        )

        validation = validate_supervised_task(
            df, "target", ["target_copy", "x"], "classification"
        )

        self.assertTrue(validation["warnings"])

    def test_seed_is_fixed_and_custom_seed_is_not_silently_ignored(self):
        df = pd.DataFrame({"x": range(100), "target": [0, 1] * 50})

        with self.assertRaises(TypeError):
            train_supervised_model(df, "target", ["x"], "classification", seed=7)

    def test_mixed_type_classification_target_is_refused(self):
        df = pd.DataFrame({
            "x": range(100),
            "target": [1] * 50 + ["a"] * 50,
        })

        with self.assertRaises(ValueError):
            validate_supervised_task(df, "target", ["x"], "classification")
        with self.assertRaises(ValueError):
            train_supervised_model(df, "target", ["x"], "classification")

    def test_trained_result_exposes_prediction_metadata(self):
        df = pd.DataFrame({
            "group": ["a", "b"] * 50,
            "value": list(range(100)),
            "target": [0, 1] * 50,
        })

        result = train_supervised_model(
            df, "target", ["group", "value"], "classification"
        )

        self.assertEqual(result["target"], "target")
        self.assertEqual(result["features"], ["group", "value"])
        self.assertEqual(result["model_name"], "logistic_regression")
        self.assertEqual(
            result["feature_kinds"],
            {"group": "categorical", "value": "numeric"},
        )

    def test_classification_prediction_uses_in_memory_pipeline(self):
        df = pd.DataFrame({
            "group": ["a", "b"] * 50,
            "value": list(range(100)),
            "target": [0, 1] * 50,
        })
        result = train_supervised_model(
            df, "target", ["group", "value"], "classification"
        )

        prediction = predict_supervised_model(
            result,
            {"group": "a", "value": "12,5"},
        )

        self.assertEqual(prediction["task"], "classification")
        self.assertIn(prediction["prediction"], (0, 1))

    def test_regression_prediction_uses_in_memory_pipeline(self):
        df = pd.DataFrame({
            "category": ["a", "b", "c", "d"] * 25,
            "x": list(range(100)),
            "y": [float(value * 2) for value in range(100)],
        })
        result = train_supervised_model(
            df, "y", ["category", "x"], "regression"
        )

        prediction = predict_supervised_model(
            result,
            {"category": "a", "x": 10},
        )

        self.assertEqual(prediction["task"], "regression")
        self.assertIsInstance(prediction["prediction"], (int, float))

    def test_prediction_validates_model_and_feature_values(self):
        df = pd.DataFrame({
            "group": ["a", "b"] * 50,
            "value": list(range(100)),
            "target": [0, 1] * 50,
        })
        result = train_supervised_model(
            df, "target", ["group", "value"], "classification"
        )

        with self.assertRaises(ValueError):
            predict_supervised_model({}, {"group": "a", "value": 1})
        with self.assertRaises(ValueError):
            predict_supervised_model(result, {"group": "a"})
        with self.assertRaises(ValueError):
            predict_supervised_model(
                result, {"group": "a", "value": 1, "unexpected": 2}
            )
        with self.assertRaises(ValueError):
            predict_supervised_model(result, {"group": "a", "value": "abc"})
        with self.assertRaises(ValueError):
            predict_supervised_model(result, {"group": "a", "value": None})
        with self.assertRaises(ValueError):
            predict_supervised_model(result, {"group": "a", "value": ["1"]})


if __name__ == "__main__":
    unittest.main()
