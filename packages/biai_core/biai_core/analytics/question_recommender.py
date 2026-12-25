import pandas as pd


def recommend_questions(df: pd.DataFrame, limit: int = 5) -> list:
    questions = []

    if int(df.isnull().sum().sum()) > 0:
        questions.append("Quelles colonnes contiennent le plus de valeurs manquantes ?")

    if int(df.duplicated().sum()) > 0:
        questions.append("Combien y a-t-il de lignes dupliquées ?")

    numeric_columns = df.select_dtypes(include="number").columns.tolist()
    for column in numeric_columns[:2]:
        questions.append(f"Quelle est la distribution de {column} ?")

    categorical_columns = df.select_dtypes(
        include=["object", "string", "category"]
    ).columns.tolist()
    for column in categorical_columns[:2]:
        questions.append(f"Quelle catégorie est la plus fréquente dans {column} ?")

    if not questions:
        questions.append("Quel est le résumé général de ce fichier ?")

    return questions[:max(0, min(limit, 5))]
