
import pandas as pd

from app.analyzer import fill_missing_values

df = pd.DataFrame({
    "Produit": ["Ordinateur", "Téléphone", "Tablette", "Écran"],
    "Prix": [5000, 2500, None, 3000],
    "Region": ["Conakry", "Labé", None, "Conakry"]
})

print("===== DONNÉES ORIGINALES =====")
print(df)

# Test 1 : remplacement par la moyenne
result_mean = fill_missing_values(df, "Prix", "mean")

print("\n===== REMPLACEMENT PAR LA MOYENNE =====")
print(result_mean)

# Test 2 : remplacement par la médiane
result_median = fill_missing_values(df, "Prix", "median")

print("\n===== REMPLACEMENT PAR LA MÉDIANE =====")
print(result_median)

# Test 3 : remplacement par le mode
result_mode = fill_missing_values(df, "Region", "mode")

print("\n===== REMPLACEMENT PAR LE MODE =====")
print(result_mode)

# Test 4 : remplacement par une valeur personnalisée
result_custom = fill_missing_values(
    df,
    "Region",
    "value",
    "Non renseigné"
)

print("\n===== REMPLACEMENT PERSONNALISÉ =====")
print(result_custom)

# Vérification : le tableau original doit rester inchangé
print("\n===== VÉRIFICATION DU TABLEAU ORIGINAL =====")
print(df)
