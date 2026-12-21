"""Deterministic, bounded local tools for specialist experts."""

import math

import numpy as np
import pandas as pd

try:
    from .expert_registry import get_expert
except ImportError:
    from expert_registry import get_expert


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

    def execute(self, name, arguments=None, expert_id=None):
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            raise ValueError("Les arguments doivent être un objet.")
        if expert_id is not None:
            expert = get_expert(expert_id)
            if expert is None:
                raise ValueError(f"Expert inconnu : {expert_id}")
        tools = {
            "dataset_profile": (self.dataset_profile, set()),
            "missing_summary": (self.missing_summary, {"column"}),
            "duplicate_summary": (self.duplicate_summary, {"columns", "limit"}),
            "numeric_summary": (self.numeric_summary, {"column"}),
            "categorical_summary": (self.categorical_summary, {"column", "limit"}),
            "correlation_summary": (self.correlation_summary, {"columns", "method"}),
            "chart_recommendations": (self.chart_recommendations, {"columns"}),
            "outliers": (self.outliers, {"columns", "limit"}),
            "unused_columns": (self.unused_columns, {"missing_threshold", "limit"}),
            "quality_recommendations": (self.quality_recommendations, set()),
            "aggregate": (self.aggregate, {"group_by", "column", "operation", "limit"}),
            "filter": (self.filter_rows, {"column", "operator", "value", "limit"}),
            "descriptive_statistics": (self.descriptive_statistics, {"columns", "column"}),
            "normality_test": (self.normality_test, {"column", "columns"}),
            "safe_statistical_test": (self.safe_statistical_test, {"test", "column", "columns", "method"}),
            "dashboard_metrics": (self.dashboard_metrics, set()),
            # Compatibility aliases; registry names are reconciled to canonical names below.
            "dataset_summary": (self.dataset_profile, set()),
            "missing_values": (self.missing_summary, {"column"}),
            "duplicates": (self.duplicate_summary, {"columns", "limit"}),
            "numeric_statistics": (self.numeric_summary, {"column"}),
            "correlations": (self.correlation_summary, {"columns", "method"}),
            "chart_recommendation": (self.chart_recommendations, {"columns"}),
            "profile": (self.dataset_profile, set()),
            "descriptive": (self.descriptive_statistics, {"columns", "column"}),
        }
        canonical_names = {
            "dataset_summary": "dataset_profile",
            "missing_values": "missing_summary",
            "duplicates": "duplicate_summary",
            "numeric_statistics": "numeric_summary",
            "correlations": "correlation_summary",
            "chart_recommendation": "chart_recommendations",
            "profile": "dataset_profile",
            "descriptive": "descriptive_statistics",
        }
        canonical_name = canonical_names.get(name, name)
        if expert_id is not None and canonical_name not in expert["allowed_tools"]:
            raise ValueError(f"Outil non autorisé pour l'expert : {name}")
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
        dtypes = {
            str(column): str(dtype)
            for column, dtype in list(self.df.dtypes.items())[:MAX_ITEMS]
        }
        columns = list(self.df.columns[:MAX_ITEMS])
        missing = int(self.df.isna().sum().sum())
        return {
            "row_count": int(len(self.df)),
            "column_count": int(len(self.df.columns)),
            "total_rows": int(len(self.df)),
            "total_columns": int(len(self.df.columns)),
            "columns": [str(column) for column in columns],
            "dtypes": dtypes,
            "dtypes_truncated": len(self.df.columns) > MAX_ITEMS,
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
        duplicates = self.df.duplicated(subset=columns, keep=False) if columns else self.df.duplicated(keep=False)
        duplicate_df = self.df.loc[duplicates]
        if columns:
            group_sizes = (
                duplicate_df.groupby(columns, dropna=False, sort=False).size()
                .loc[lambda counts: counts > 1]
                .sort_values(ascending=False)
                .astype(int)
                .tolist()
            )
        else:
            group_sizes = (
                duplicate_df.groupby(list(self.df.columns), dropna=False, sort=False).size()
                .loc[lambda counts: counts > 1]
                .sort_values(ascending=False)
                .astype(int)
                .tolist()
            )
        return {
            "duplicate_row_count": int(duplicates.sum()),
            "duplicate_group_count": int(len(group_sizes)),
            "group_sizes": group_sizes[:MAX_ITEMS],
            "group_sizes_truncated": len(group_sizes) > MAX_ITEMS,
        }

    def outliers(self, arguments):
        columns = arguments.get("columns")
        columns = list(self.df.select_dtypes(include="number").columns) if columns is None else self._validate_columns(columns)
        limit = self._bounded_limit(arguments.get("limit", MAX_ITEMS))
        result = {}
        for name in columns[:MAX_ITEMS]:
            if not pd.api.types.is_numeric_dtype(self.df[name]):
                continue
            series = pd.to_numeric(self.df[name], errors="coerce").dropna()
            if series.empty:
                result[str(name)] = {"outlier_count": 0, "row_indices": [], "row_indices_truncated": False}
                continue
            q1, q3 = series.quantile([0.25, 0.75])
            iqr = q3 - q1
            lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            mask = self.df[name].notna() & ~self.df[name].between(lower, upper)
            indices = [str(index) for index in self.df.index[mask][:limit]]
            count = int(mask.sum())
            result[str(name)] = {
                "lower_bound": float(lower),
                "upper_bound": float(upper),
                "outlier_count": count,
                "row_indices": indices,
                "row_indices_truncated": count > len(indices),
            }
        return {"columns": result, "columns_truncated": len(columns) > MAX_ITEMS}

    def unused_columns(self, arguments):
        threshold = arguments.get("missing_threshold", 0.8)
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
            raise ValueError("missing_threshold doit etre entre 0 et 1.")
        rows = len(self.df)
        unused = []
        for name in self.df.columns:
            missing_ratio = float(self.df[name].isna().mean()) if rows else 1.0
            unique_count = int(self.df[name].nunique(dropna=False))
            reasons = []
            if rows and unique_count <= 1:
                reasons.append("constant")
            if missing_ratio >= threshold:
                reasons.append("mostly_missing")
            if reasons:
                unused.append({
                    "column": str(name),
                    "reasons": reasons,
                    "missing_ratio": round(missing_ratio, 6),
                    "unique_count": unique_count,
                })
        limit = self._bounded_limit(arguments.get("limit", MAX_ITEMS))
        return {
            "columns": unused[:limit],
            "count": len(unused),
            "truncated": len(unused) > limit,
        }

    def quality_recommendations(self, arguments):
        unused = self.unused_columns({"limit": MAX_ITEMS})
        duplicate = self.duplicate_summary({})
        missing = self.missing_summary({})
        recommendations = []
        if unused["count"]:
            recommendations.append("Review the unused/constant/high-missing columns.")
        if duplicate["duplicate_row_count"]:
            recommendations.append("Investigate duplicate records.")
        if missing["row_count"] and missing["columns"]:
            recommendations.append("Address missing values before modeling.")
        return {
            "recommendations": recommendations[:MAX_ITEMS],
            "duplicate_row_count": duplicate["duplicate_row_count"],
            "unused_column_count": unused["count"],
        }

    def aggregate(self, arguments):
        group_by = arguments.get("group_by")
        if isinstance(group_by, str):
            groups = [group_by]
        elif isinstance(group_by, (list, tuple)):
            groups = list(group_by)
        else:
            raise ValueError("group_by doit etre une colonne ou une liste.")
        for column in groups:
            self._validate_column(column)
        column = arguments.get("column")
        self._validate_column(column)
        operation = arguments.get("operation", "count")
        if operation not in ("sum", "mean", "count", "min", "max"):
            raise ValueError("Operation d'agregation non autorisee.")
        grouped = self.df.groupby(groups, dropna=False, sort=False)[column]
        if operation == "count":
            values = grouped.count()
        else:
            values = getattr(grouped, operation)()
        rows = []
        for keys, value in values.items():
            key_tuple = keys if isinstance(keys, tuple) else (keys,)
            row = {str(name): json_safe(key) for name, key in zip(groups, key_tuple)}
            row["value"] = json_safe(value)
            rows.append(row)
        limit = self._bounded_limit(arguments.get("limit", MAX_ITEMS))
        return {"rows": rows[:limit], "row_count": len(rows), "truncated": len(rows) > limit}

    def filter_rows(self, arguments):
        column = arguments.get("column")
        self._validate_column(column)
        operator = arguments.get("operator", "eq")
        value = arguments.get("value")
        series = self.df[column]
        if operator not in ("eq", "ne", "gt", "gte", "lt", "lte"):
            raise ValueError("Operateur de filtre non autorise.")
        if operator in ("eq", "ne"):
            mask = getattr(series, "eq" if operator == "eq" else "ne")(value)
        else:
            numeric = pd.to_numeric(series, errors="coerce")
            mask = getattr(numeric, {"gt": "gt", "gte": "ge", "lt": "lt", "lte": "le"}[operator])(value)
        mask = mask.fillna(False)
        indices = [str(index) for index in self.df.index[mask]]
        limit = self._bounded_limit(arguments.get("limit", MAX_ITEMS))
        return {
            "row_count": int(mask.sum()),
            "row_indices": indices[:limit],
            "row_indices_truncated": len(indices) > limit,
        }

    def descriptive_statistics(self, arguments):
        columns = arguments.get("columns")
        if columns is None and arguments.get("column") is not None:
            columns = [arguments["column"]]
        if columns is None:
            columns = list(self.df.select_dtypes(include="number").columns)
        columns = self._validate_columns(columns)
        result = {}
        for name in columns:
            if not pd.api.types.is_numeric_dtype(self.df[name]):
                raise ValueError(f"La colonne n'est pas numerique : {name}")
            series = pd.to_numeric(self.df[name], errors="coerce").dropna()
            result[str(name)] = {
                "count": int(series.count()),
                "mean": float(series.mean()) if len(series) else None,
                "std": float(series.std()) if len(series) > 1 else None,
                "min": float(series.min()) if len(series) else None,
                "median": float(series.median()) if len(series) else None,
                "max": float(series.max()) if len(series) else None,
            }
        return {"columns": result, "columns_truncated": len(columns) > MAX_ITEMS}

    def normality_test(self, arguments):
        column = arguments.get("column")
        if column is None and arguments.get("columns"):
            column = arguments["columns"][0]
        self._validate_column(column)
        if not pd.api.types.is_numeric_dtype(self.df[column]):
            raise ValueError(f"La colonne n'est pas numerique : {column}")
        series = pd.to_numeric(self.df[column], errors="coerce").dropna()
        if len(series) < 8:
            return {"column": str(column), "assessment": "insufficient_data", "count": int(len(series))}
        mean = float(series.mean())
        std = float(series.std())
        if std == 0:
            return {"column": str(column), "assessment": "not_normal", "count": int(len(series)), "skewness": 0.0, "excess_kurtosis": None}
        centered = series - mean
        skewness = float((centered.pow(3).mean()) / (std ** 3))
        kurtosis = float((centered.pow(4).mean()) / (std ** 4) - 3)
        assessment = "normal" if abs(skewness) < 1 and abs(kurtosis) < 2 else "not_normal"
        return {
            "column": str(column),
            "assessment": assessment,
            "count": int(len(series)),
            "skewness": skewness,
            "excess_kurtosis": kurtosis,
        }

    def safe_statistical_test(self, arguments):
        test = arguments.get("test", "correlation")
        if test in ("correlation", "correlations"):
            return self.correlation_summary(arguments)
        if test in ("normality", "normality_test"):
            return self.normality_test(arguments)
        raise ValueError("Test statistique non autorise.")

    def dashboard_metrics(self, arguments):
        return {
            "row_count": int(len(self.df)),
            "column_count": int(len(self.df.columns)),
            "missing_cells": int(self.df.isna().sum().sum()),
            "duplicate_row_count": int(self.df.duplicated(keep=False).sum()),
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


def execute_expert_tool(df, name, arguments=None, expert_id=None):
    return ExpertTools(df).execute(name, arguments, expert_id=expert_id)
