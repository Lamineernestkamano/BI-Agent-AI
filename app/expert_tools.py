"""Deterministic, bounded local tools for specialist experts."""

import math

import numpy as np
import pandas as pd


MAX_ITEMS = 20


def json_safe(value):
    """Convert pandas/numpy values into ordinary JSON-serializable values."""
    if value is None:
        return None
    if isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, np.generic):
        return json_safe(value.item())
    if hasattr(value, "isoformat"):
        return value.isoformat()
    try:
        if bool(pd.isna(value)):
            return None
    except (TypeError, ValueError):
        pass
    return str(value)


class ExpertTools:
    def __init__(self, df):
        if not isinstance(df, pd.DataFrame):
            raise TypeError("df must be a pandas DataFrame")
        self.df = df

    def execute(self, name, arguments=None):
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            raise ValueError("Les arguments doivent être un objet.")
        tools = {
            "dataset_profile": (self.dataset_profile, set()),
            "missing_summary": (self.missing_summary, {"column"}),
            "duplicate_summary": (self.duplicate_summary, {"columns", "limit"}),
            "numeric_summary": (self.numeric_summary, {"column"}),
            "categorical_summary": (self.categorical_summary, {"column", "limit"}),
            "correlation_summary": (self.correlation_summary, {"columns", "method"}),
            "chart_recommendations": (self.chart_recommendations, {"columns"}),
        }
        if name not in tools:
            raise ValueError(f"Outil non autorisé : {name}")
        tool, allowed_arguments = tools[name]
        unknown = set(arguments) - allowed_arguments
        if unknown:
            raise ValueError("Arguments non autorisés : " + ", ".join(sorted(unknown)))
        return json_safe(tool(arguments))

    def _validate_column(self, column):
        if column not in self.df.columns:
            raise ValueError(f"Colonne introuvable : {column}")
        return column

    def _validate_columns(self, columns):
        if columns is None:
            return list(self.df.columns)
        if not isinstance(columns, (list, tuple)):
            raise ValueError("columns doit être une liste.")
        if any(not isinstance(column, str) for column in columns):
            raise ValueError("Les noms de colonnes doivent être des chaînes.")
        for column in columns:
            self._validate_column(column)
        return list(dict.fromkeys(columns))[:MAX_ITEMS]

    def dataset_profile(self, arguments):
        dtypes = {str(column): str(dtype) for column, dtype in self.df.dtypes.items()}
        columns = list(self.df.columns[:MAX_ITEMS])
        missing = int(self.df.isna().sum().sum())
        return {
            "row_count": int(len(self.df)),
            "column_count": int(len(self.df.columns)),
            "total_rows": int(len(self.df)),
            "total_columns": int(len(self.df.columns)),
            "columns": [str(column) for column in columns],
            "dtypes": dtypes,
            "missing_cells": missing,
            "duplicate_rows": int(self.df.duplicated(keep=False).sum()),
            "columns_truncated": len(self.df.columns) > MAX_ITEMS,
        }

    def missing_summary(self, arguments):
        column = arguments.get("column")
        if column is not None:
            self._validate_column(column)
            columns = [column]
        else:
            columns = list(self.df.columns)
        rows = len(self.df)
        return {
            "row_count": int(rows),
            "columns": [
                {
                    "column": str(name),
                    "missing_count": int(self.df[name].isna().sum()),
                    "missing_percent": round(float(self.df[name].isna().mean() * 100), 6) if rows else 0.0,
                }
                for name in columns
            ],
        }

    def duplicate_summary(self, arguments):
        columns = arguments.get("columns")
        if columns is not None:
            columns = self._validate_columns(columns)
        limit = self._bounded_limit(arguments.get("limit", 20))
        duplicates = self.df.duplicated(subset=columns, keep=False) if columns else self.df.duplicated(keep=False)
        duplicate_df = self.df.loc[duplicates]
        return {
            "duplicate_row_count": int(duplicates.sum()),
            "rows": duplicate_df.head(limit).to_dict(orient="records"),
            "truncated": int(duplicates.sum()) > limit,
        }

    def numeric_summary(self, arguments):
        column = arguments.get("column")
        if column is not None:
            self._validate_column(column)
            if not pd.api.types.is_numeric_dtype(self.df[column]):
                raise ValueError(f"La colonne n'est pas numérique : {column}")
            columns = [column]
        else:
            columns = list(self.df.select_dtypes(include="number").columns)

        summaries = {}
        for name in columns:
            series = pd.to_numeric(self.df[name], errors="coerce").dropna()
            summaries[str(name)] = {
                "count": int(series.count()),
                "mean": float(series.mean()) if len(series) else None,
                "std": float(series.std()) if len(series) > 1 else None,
                "min": float(series.min()) if len(series) else None,
                "25_percent": float(series.quantile(0.25)) if len(series) else None,
                "50_percent": float(series.quantile(0.50)) if len(series) else None,
                "75_percent": float(series.quantile(0.75)) if len(series) else None,
                "max": float(series.max()) if len(series) else None,
            }
        return {"columns": summaries} if column is None else summaries[str(column)]

    def categorical_summary(self, arguments):
        column = arguments.get("column")
        if column is not None:
            self._validate_column(column)
            columns = [column]
        else:
            columns = list(self.df.select_dtypes(exclude="number").columns)
        limit = self._bounded_limit(arguments.get("limit", 20))
        summaries = {}
        for name in columns:
            counts = self.df[name].astype("string").value_counts(dropna=False).head(limit)
            categories = [
                {"value": None if pd.isna(value) else str(value), "count": int(count)}
                for value, count in counts.items()
            ]
            summaries[str(name)] = {
                "categories": categories,
                "unique_count": int(self.df[name].nunique(dropna=False)),
                "truncated": int(self.df[name].nunique(dropna=False)) > limit,
            }
        if column is not None:
            result = summaries[str(column)]
            result["column"] = str(column)
            return result
        return {"columns": summaries}

    def correlation_summary(self, arguments):
        columns = arguments.get("columns")
        if columns is None:
            columns = list(self.df.select_dtypes(include="number").columns)
        else:
            columns = self._validate_columns(columns)
        for column in columns:
            if not pd.api.types.is_numeric_dtype(self.df[column]):
                raise ValueError(f"La colonne n'est pas numérique : {column}")
        method = arguments.get("method", "pearson")
        if method not in ("pearson", "spearman", "kendall"):
            raise ValueError("Méthode de corrélation non autorisée.")
        matrix = self.df.loc[:, columns[:MAX_ITEMS]].corr(method=method)
        return {
            "method": method,
            "columns": [str(column) for column in matrix.columns],
            "correlations": matrix.to_dict(),
        }

    def chart_recommendations(self, arguments):
        columns = arguments.get("columns")
        if columns is None:
            columns = list(self.df.columns)
        else:
            columns = self._validate_columns(columns)
        numeric = [name for name in columns if pd.api.types.is_numeric_dtype(self.df[name])]
        categorical = [name for name in columns if not pd.api.types.is_numeric_dtype(self.df[name])]
        recommendations = []
        if categorical:
            recommendations.append({
                "chart": "bar",
                "columns": [str(column) for column in categorical[:MAX_ITEMS]],
                "reason": "Compare category frequencies or totals.",
            })
        if numeric:
            recommendations.append({
                "chart": "histogram",
                "columns": [str(column) for column in numeric[:MAX_ITEMS]],
                "reason": "Inspect numeric distributions.",
            })
        if numeric and categorical:
            recommendations.append({
                "chart": "grouped_bar",
                "columns": [str(column) for column in (categorical + numeric)[:MAX_ITEMS]],
                "reason": "Compare numeric values across categories.",
            })
        if len(numeric) >= 2:
            recommendations.append({
                "chart": "scatter",
                "columns": [str(column) for column in numeric[:2]],
                "reason": "Inspect the relationship between two numeric columns.",
            })
        return {"recommendations": recommendations[:MAX_ITEMS]}

    @staticmethod
    def _bounded_limit(limit):
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise ValueError("La limite doit être un entier.")
        return max(0, min(limit, MAX_ITEMS))


ExpertToolRegistry = ExpertTools
ToolRegistry = ExpertTools


def execute_expert_tool(df, name, arguments=None):
    return ExpertTools(df).execute(name, arguments)
