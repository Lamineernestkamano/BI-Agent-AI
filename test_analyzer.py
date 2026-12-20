
from app.analyzer import analyze_file

report = analyze_file("data/ventes_test.csv")

print("\n===== RAPPORT D'ANALYSE =====")

print("\nInformations générales :")
print(report["overview"])

print("\nTypes de colonnes :")
print(report["column_types"])

print("\nValeurs manquantes :")
print(report["missing_values"])

print("\nStatistiques numériques :")
print(report["numeric_statistics"])
