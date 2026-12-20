
import pandas as pd

from app.analyzer import calculate_quality_score

df = pd.DataFrame({
    "Produit": ["Ordinateur", "Téléphone", "Tablette", "Ordinateur"],
    "Prix": [5000, 2500, 1800, 5000],
    "Quantite": [2, 5, 3, 2],
    "Region": ["Conakry", "Labé", None, "Conakry"]
})

result = calculate_quality_score(df)

print("===== TEST DU SCORE DE QUALITÉ =====")

print("Score global :", result["overall_score"], "%")
print("Complétude :", result["completeness_score"], "%")
print("Unicité :", result["uniqueness_score"], "%")
print("Cellules manquantes :", result["missing_cells"])
print("Lignes dupliquées :", result["duplicate_rows"])
