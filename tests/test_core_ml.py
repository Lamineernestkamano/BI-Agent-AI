import unittest

import app.ml_tools as legacy_ml
from biai_core.ml import supervised


class TestCoreMl(unittest.TestCase):
    def test_ml_wrapper_reexports_core(self):
        for name in ("validate_test_size", "validate_supervised_task",
                     "train_supervised_model", "predict_supervised_model"):
            self.assertIs(getattr(legacy_ml, name), getattr(supervised, name))
        for name in ("SEED", "MIN_ROWS", "MIN_CLASS_ROWS", "CLASSIFICATION_LABEL_KINDS"):
            self.assertEqual(getattr(legacy_ml, name), getattr(supervised, name))
