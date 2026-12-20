
import pandas as pd

from app.analyzer import detect_invalid_values

df = pd.DataFrame({
    "Prix": [100, -50, 200],
    "Quantite": [2, 3, -1]
})

result = detect_invalid_values(df)

print("===== TEST DES VALEURS INCOHÉRENTES =====")

for item in result:
    print(item)
