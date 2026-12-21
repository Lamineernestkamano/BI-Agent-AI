
from pathlib import Path
from io import BytesIO

import pandas as pd

SUPPORTED_FORMATS = {".csv", ".xlsx"}
MAX_FILE_SIZE = 200 * 1024 * 1024


def load_dataset(file_source) -> pd.DataFrame:
    """Charge un fichier CSV ou Excel depuis un chemin ou Streamlit."""

    if hasattr(file_source, "read"):
        file_name = file_source.name
        file_size = file_source.size
        file_source.seek(0)
        source = file_source
    else:
        path = Path(file_source)

        if not path.exists():
            raise FileNotFoundError(f"Fichier introuvable : {path}")

        file_name = path.name
        file_size = path.stat().st_size
        source = path

    extension = Path(file_name).suffix.lower()

    if extension not in SUPPORTED_FORMATS:
        raise ValueError("Format non accepté. Utilisez CSV ou XLSX.")

    if file_size > MAX_FILE_SIZE:
        raise ValueError("Le fichier dépasse la limite de 200 Mo.")

    if extension == ".csv":
        try:
            df = pd.read_csv(
                source,
                sep=None,
                engine="python",
                encoding="utf-8-sig"
            )
        except UnicodeDecodeError:
            source.seek(0)
            df = pd.read_csv(
                source,
                sep=None,
                engine="python",
                encoding="latin-1"
            )
    else:
        df = pd.read_excel(source, engine="openpyxl")

    if df.empty:
        raise ValueError("Le fichier ne contient aucune donnée.")

    if len(df.columns) == 0:
        raise ValueError("Le fichier ne contient aucune colonne.")

    return df


def analyze_dataframe(df: pd.DataFrame) -> dict:
    """Analyse un DataFrame et produit un rapport statistique."""

    if df.empty:
        raise ValueError("Impossible d'analyser un tableau vide.")

    total_rows = len(df)
    total_columns = len(df.columns)

    missing_values = df.isnull().sum()

    missing_report = pd.DataFrame({
        "column": missing_values.index,
        "missing_count": missing_values.values,
        "missing_percentage": (
            missing_values.values / total_rows * 100
        ).round(2)
    })

    duplicate_rows = int(df.duplicated().sum())

    column_types = {
        column: str(dtype)
        for column, dtype in df.dtypes.items()
    }

    numeric_df = df.select_dtypes(include="number")

    numeric_statistics = (
        numeric_df.describe().round(2).to_dict()
        if not numeric_df.empty else {}
    )

    return {
        "overview": {
            "total_rows": total_rows,
            "total_columns": total_columns,
            "duplicate_rows": duplicate_rows
        },
        "column_types": column_types,
        "missing_values": missing_report.to_dict(orient="records"),
        "numeric_statistics": numeric_statistics
    }


def analyze_file(file_path: str) -> dict:
    """Charge et analyse un fichier."""

    df = load_dataset(file_path)
    return analyze_dataframe(df)

def detect_outliers(df: pd.DataFrame) -> list:
    """
    Détecte les valeurs potentiellement extrêmes avec la méthode IQR.
    Ne supprime et ne modifie aucune donnée.
    """

    numeric_columns = df.select_dtypes(include="number").columns

    results = []

    for column in numeric_columns:

        values = df[column].dropna()

        if values.empty:
            continue

        # Calcul des quartiles
        q1 = values.quantile(0.25)
        q3 = values.quantile(0.75)

        # Calcul de l'écart interquartile
        iqr = q3 - q1

        # Calcul des limites
        lower_limit = q1 - (1.5 * iqr)
        upper_limit = q3 + (1.5 * iqr)

        # Identification des valeurs extrêmes
        outliers = values[~values.between(lower_limit, upper_limit)]

        results.append({
            "column": column,
            "q1": round(float(q1), 2),
            "q3": round(float(q3), 2),
            "iqr": round(float(iqr), 2),
            "lower_limit": round(float(lower_limit), 2),
            "upper_limit": round(float(upper_limit), 2),
            "outlier_count": len(outliers),
            "outlier_values": outliers.tolist()
        })

    return results


def summarize_immediate_diagnostics(df: pd.DataFrame) -> dict:
    """Retourne les indicateurs immédiats affichés après l'import."""

    outliers = detect_outliers(df)
    duplicate_mask = df.duplicated(keep=False)

    return {
        "missing_count": int(df.isnull().sum().sum()),
        "missing_by_column": {
            str(column): int(count)
            for column, count in df.isnull().sum().items()
            if int(count) > 0
        },
        "duplicate_count": int(df.duplicated(keep="first").sum()),
        "duplicate_rows": df[duplicate_mask].head(100).to_dict(orient="records"),
        "outlier_count": sum(
            int(result["outlier_count"]) for result in outliers
        ),
        "outlier_details": outliers,
    }

def detect_invalid_values(df: pd.DataFrame) -> list:
    """
    Détecte les valeurs numériques négatives.
    Ne modifie aucune donnée.
    """

    results = []

    numeric_columns = df.select_dtypes(include="number").columns

    for column in numeric_columns:

        invalid_values = df[df[column] < 0][column]

        results.append({
            "column": column,
            "invalid_count": len(invalid_values),
            "invalid_values": invalid_values.tolist()
        })

    return results

def detect_useless_columns(df: pd.DataFrame) -> list:
    """
    Détecte les colonnes entièrement vides
    ou contenant une seule valeur distincte.
    Ne supprime aucune colonne.
    """

    results = []

    for column in df.columns:

        if df[column].isnull().all():
            reason = "Colonne entièrement vide"

        elif df[column].nunique(dropna=True) <= 1:
            reason = "Une seule valeur distincte"

        else:
            continue

        results.append({
            "column": column,
            "reason": reason
        })

    return results

def detect_duplicates(df: pd.DataFrame) -> dict:
    """
    Détecte les lignes dupliquées et les affiche.
    Ne supprime aucune donnée.
    """

    duplicate_mask = df.duplicated(keep=False)

    duplicate_rows = df[duplicate_mask]

    return {
        "duplicate_count": int(df.duplicated().sum()),
        "duplicate_groups": int(
            df.duplicated(keep="first").sum()
        ),
        "duplicate_rows": duplicate_rows
    }

def calculate_quality_score(df: pd.DataFrame) -> dict:
    """
    Calcule un score de qualité des données sur 100.
    Critères : complétude et unicité.
    Ne modifie aucune donnée.
    """

    if df.empty or len(df.columns) == 0:
        raise ValueError("Impossible de calculer le score sur un tableau vide.")

    total_cells = df.size
    missing_cells = int(df.isnull().sum().sum())

    completeness_score = (
        (total_cells - missing_cells) / total_cells
    ) * 100

    duplicate_count = int(df.duplicated().sum())

    uniqueness_score = (
        (len(df) - duplicate_count) / len(df)
    ) * 100

    overall_score = (
        completeness_score + uniqueness_score
    ) / 2

    return {
        "overall_score": round(overall_score, 2),
        "completeness_score": round(completeness_score, 2),
        "uniqueness_score": round(uniqueness_score, 2),
        "missing_cells": missing_cells,
        "duplicate_rows": duplicate_count
    }

def detect_numeric_text_columns(df: pd.DataFrame) -> list:
    """
    Détecte les colonnes textuelles dont les valeurs
    peuvent être converties en nombres.
    Ne modifie aucune donnée.
    """

    results = []

    for column in df.select_dtypes(include=["object", "str"]).columns:

        values = df[column].dropna().astype(str).str.strip()

        values = values[values != ""]

        if values.empty:
            continue

        converted = pd.to_numeric(values, errors="coerce")

        if converted.notna().all():
            results.append({
                "column": column,
                "detected_count": len(values),
                "sample_values": values.head(5).tolist(),
                "recommendation": "Vérifier si une conversion numérique est nécessaire."
            })

    return results

def fill_missing_values(
    df: pd.DataFrame,
    column: str,
    strategy: str,
    custom_value=None
) -> pd.DataFrame:
    """
    Remplace les valeurs manquantes dans une colonne.
    Retourne une copie sans modifier le DataFrame original.
    """

    if column not in df.columns:
        raise ValueError(f"Colonne introuvable : {column}")

    if not df[column].isnull().any():
        raise ValueError("Cette colonne ne contient aucune valeur manquante.")

    cleaned_df = df.copy()

    if strategy == "mean":
        if not pd.api.types.is_numeric_dtype(df[column]):
            raise ValueError("La moyenne nécessite une colonne numérique.")

        replacement = df[column].mean()

    elif strategy == "median":
        if not pd.api.types.is_numeric_dtype(df[column]):
            raise ValueError("La médiane nécessite une colonne numérique.")

        replacement = df[column].median()

    elif strategy == "mode":
        modes = df[column].mode(dropna=True)

        if modes.empty:
            raise ValueError("Impossible de calculer le mode.")

        replacement = modes.iloc[0]

    elif strategy == "value":
        if custom_value is None:
            raise ValueError("Veuillez fournir une valeur de remplacement.")

        replacement = custom_value

    else:
        raise ValueError("Méthode de remplacement non reconnue.")

    cleaned_df[column] = cleaned_df[column].fillna(replacement)

    return cleaned_df

