
import pandas as pd

from app.analyzer import detect_numeric_text_columns

df = pd.DataFrame({
    "Produit": ["Ordinateur", "Téléphone", "Tablette"],
    "Prix": ["5000", "2500", "1800"],
    "Quantite": ["2", "5", "3"],
    "Region": ["Conakry", "Labé", "Kindia"],
    "Code_Client": ["00125", "00126", "00127"]
})

result = detect_numeric_text_columns(df)

print("===== TEST DES NOMBRES STOCKÉS EN TEXTE =====")

for item in result:
    print(item)
