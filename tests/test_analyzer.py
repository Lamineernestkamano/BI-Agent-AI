
import unittest
import pandas as pd

from app.analyzer import analyze_dataframe


class TestAnalyzer(unittest.TestCase):

    def setUp(self):
        self.df = pd.DataFrame({
            "Produit": ["Ordinateur", "Téléphone", "Tablette", "Ordinateur"],
            "Prix": [5000, 2500, 1800, 5000],
            "Quantite": [2, 5, 3, 2],
            "Region": ["Conakry", "Labé", None, "Conakry"]
        })

    def test_total_rows(self):
        report = analyze_dataframe(self.df)
        self.assertEqual(report["overview"]["total_rows"], 4)

    def test_duplicate_rows(self):
        report = analyze_dataframe(self.df)
        self.assertEqual(report["overview"]["duplicate_rows"], 1)

    def test_missing_values(self):
        report = analyze_dataframe(self.df)
        region = next(
            item for item in report["missing_values"]
            if item["column"] == "Region"
        )
        self.assertEqual(region["missing_count"], 1)

    def test_numeric_statistics(self):
        report = analyze_dataframe(self.df)
        self.assertIn("Prix", report["numeric_statistics"])
        self.assertIn("Quantite", report["numeric_statistics"])

    def test_empty_dataframe(self):
        with self.assertRaises(ValueError):
            analyze_dataframe(pd.DataFrame())


if __name__ == "__main__":
    unittest.main()
