import math

import pandas as pd

try:
    from .analyzer import analyze_dataframe, detect_duplicates, detect_outliers
except ImportError:
    from analyzer import analyze_dataframe, detect_duplicates, detect_outliers


def json_safe(value):
    if hasattr(value, "item"):
        return json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if pd.isna(value):
        return None
    return value


class ToolRegistry:
    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.tools = {
            "dataset_summary": self.dataset_summary,
            "column_types": self.column_types,
            "missing_values": self.missing_values,
            "duplicates": self.duplicates,
            "outliers": self.outliers,
            "numeric_statistics": self.numeric_statistics,
            "categorical_summary": self.categorical_summary,
            "preview": self.preview,
        }
        self.allowed_arguments = {
            "dataset_summary": set(),
            "column_types": set(),
            "missing_values": set(),
            "duplicates": set(),
            "outliers": set(),
            "numeric_statistics": {"column"},
            "categorical_summary": {"column", "limit"},
            "preview": {"limit"},
        }

    def execute(self, name: str, arguments: dict) -> dict:
        if name not in self.tools:
            raise ValueError(f"Outil non autorisé : {name}")
        if not isinstance(arguments, dict):
            raise ValueError("Les arguments doivent être un objet.")
        unknown_arguments = set(arguments) - self.allowed_arguments[name]
        if unknown_arguments:
            raise ValueError(
                "Arguments non autorisés : " + ", ".join(sorted(unknown_arguments))
            )
        return json_safe(self.tools[name](arguments))

    def dataset_summary(self, arguments: dict) -> dict:
        report = analyze_dataframe(self.df)
        return {
            "total_rows": report["overview"]["total_rows"],
            "total_columns": report["overview"]["total_columns"],
            "duplicate_rows": report["overview"]["duplicate_rows"],
        }

    def column_types(self, arguments: dict) -> dict:
        return {
            "columns": [
                {"name": str(column), "type": str(dtype)}
                for column, dtype in self.df.dtypes.items()
            ]
        }

    def missing_values(self, arguments: dict) -> dict:
        counts = self.df.isnull().sum()
        return {
            "missing_by_column": [
                {"column": str(column), "missing_count": int(count)}
                for column, count in counts.items()
                if int(count) > 0
            ]
        }

    def duplicates(self, arguments: dict) -> dict:
        result = detect_duplicates(self.df)
        return {
            "duplicate_count": result["duplicate_count"],
            "rows": result["duplicate_rows"].head(20).to_dict(orient="records"),
        }

    def outliers(self, arguments: dict) -> dict:
        outliers = detect_outliers(self.df)
        bounded = []
        for detail in outliers:
            values = detail["outlier_values"]
            bounded.append({
                **detail,
                "outlier_values": values[:20],
                "outlier_values_truncated": len(values) > 20,
            })
        return {"outliers": bounded}

    def numeric_statistics(self, arguments: dict) -> dict:
        column = arguments.get("column")
        if column is not None:
            if column not in self.df.columns:
                raise ValueError(f"Colonne introuvable : {column}")
            if not pd.api.types.is_numeric_dtype(self.df[column]):
                raise ValueError(f"La colonne n'est pas numérique : {column}")
            values = self.df[[column]].describe().to_dict()
            return {str(column): values[column]}

        numeric_df = self.df.select_dtypes(include="number")
        return numeric_df.describe().to_dict()

    def categorical_summary(self, arguments: dict) -> dict:
        limit = arguments.get("limit", 20)
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise ValueError("La limite doit être un entier.")
        if limit < 1:
            raise ValueError("La limite doit être supérieure ou égale à 1.")
        limit = min(limit, 20)
        column = arguments.get("column")
        if column is None:
            columns = [
                str(name)
                for name in self.df.select_dtypes(exclude="number").columns
            ]
            return {
                "columns": columns[:20],
                "columns_truncated": len(columns) > 20,
            }
        if column not in self.df.columns:
            raise ValueError(f"Colonne introuvable : {column}")
        series = self.df[column]
        if pd.api.types.is_numeric_dtype(series):
            raise ValueError(f"La colonne n'est pas catégorielle : {column}")
        counts = series.value_counts(dropna=False)
        categories = []
        for value, count in counts.head(limit).items():
            categories.append({
                "value": None if pd.isna(value) else json_safe(value),
                "count": int(count),
            })
        unique_count = int(series.nunique(dropna=False))
        return {
            "column": str(column),
            "row_count": int(len(series)),
            "unique_count": unique_count,
            "most_frequent": dict(categories[0]) if categories else None,
            "categories": categories,
            "truncated": unique_count > limit,
        }

    def preview(self, arguments: dict) -> dict:
        limit = arguments.get("limit", 10)
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise ValueError("La limite doit être un entier.")
        limit = max(0, min(limit, 20))
        return {"rows": self.df.head(limit).to_dict(orient="records")}
