import pandas as pd

from app.analyzer import detect_useless_columns

df = pd.DataFrame({
    "Produit": ["Ordinateur", "Téléphone", "Tablette"],
    "Pays": ["Guinée", "Guinée", "Guinée"],
    "Commentaire": [None, None, None],
    "Prix": [5000, 2500, 1800]
})

result = detect_useless_columns(df)

print("===== TEST DES COLONNES INUTILES =====")

for item in result:
    print(item)