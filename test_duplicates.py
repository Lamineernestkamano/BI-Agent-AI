
import pandas as pd

from app.analyzer import detect_duplicates

df = pd.DataFrame({
    "Produit": ["Ordinateur", "Téléphone", "Tablette", "Ordinateur"],
    "Prix": [5000, 2500, 1800, 5000],
    "Quantite": [2, 5, 3, 2]
})

result = detect_duplicates(df)

print("===== TEST DE DÉTECTION DES DOUBLONS =====")

print("Nombre de lignes dupliquées :",
      result["duplicate_count"])

print("Nombre de lignes appartenant à des doublons :",
      len(result["duplicate_rows"]))

print("\nLignes concernées :")
print(result["duplicate_rows"])
