"""Prudential base workflows for supervised machine-learning tasks."""

import numbers

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor


SEED = 42
MIN_ROWS = 100
MIN_CLASS_ROWS = 20
CLASSIFICATION_LABEL_KINDS = {
    "boolean",
    "bytes",
    "floating",
    "integer",
    "mixed-integer-float",
    "string",
}


def _validate_classification_labels(target, series):
    non_null = series.dropna()
    inferred_kind = pd.api.types.infer_dtype(non_null, skipna=True)
    if inferred_kind == "categorical":
        categories = pd.Series(list(non_null.cat.categories), dtype=object)
        inferred_kind = pd.api.types.infer_dtype(categories, skipna=True)
    if inferred_kind not in CLASSIFICATION_LABEL_KINDS:
        raise ValueError(
            f"Classification target '{target}' must contain a single compatible "
            f"label type (found {inferred_kind})"
        )


def _json_value(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        return float(value)
    return value


def _normalized_task(task):
    normalized = str(task).strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "classifier": "classification",
        "classification": "classification",
        "regressor": "regression",
        "regression": "regression",
    }
    if normalized not in aliases:
        raise ValueError("Task must be 'classification' or 'regression'")
    return aliases[normalized]


def validate_supervised_task(df, target, features, task):
    """Validate a supervised task and return policy information."""
    if not isinstance(df, pd.DataFrame):
        raise ValueError("df must be a pandas DataFrame")

    task = _normalized_task(task)
    if target not in df.columns:
        raise ValueError(f"Target column '{target}' is missing")
    if not features:
        raise ValueError("At least one feature column is required")

    missing_features = [column for column in features if column not in df.columns]
    if missing_features:
        raise ValueError(f"Unknown feature columns: {', '.join(missing_features)}")
    if len(df) < MIN_ROWS:
        raise ValueError(f"Supervised training requires at least {MIN_ROWS} rows")
    if df[target].isna().any():
        raise ValueError(f"Target '{target}' cannot contain missing values")
    for feature in features:
        if pd.api.types.is_datetime64_any_dtype(df[feature]):
            raise ValueError(f"Feature '{feature}' has unsupported datetime values")

    warnings = []
    target_name = str(target).lower()
    if target in features:
        warnings.append("Target column is also listed as a feature (possible leakage)")

    for feature in features:
        feature_name = str(feature).lower()
        if target_name in feature_name or feature_name in target_name:
            warnings.append(f"Feature '{feature}' may leak target '{target}'")
        if feature_name in {"id", "index"} or feature_name.endswith("_id"):
            warnings.append(f"Identifier feature '{feature}' may leak row identity")

    if task == "classification":
        _validate_classification_labels(target, df[target])
        counts = df[target].dropna().value_counts()
        rare = counts[counts < MIN_CLASS_ROWS]
        if rare.empty:
            if len(counts) < 2:
                raise ValueError("Classification requires at least two target classes")
        else:
            details = ", ".join(f"{_json_value(label)}={int(count)}" for label, count in rare.items())
            raise ValueError(
                f"Classification refuses rare classes (minimum {MIN_CLASS_ROWS} rows per class): {details}"
            )
    elif not pd.api.types.is_numeric_dtype(df[target]):
        raise ValueError("Regression target must be numeric")

    return {
        "valid": True,
        "task": task,
        "row_count": len(df),
        "warnings": list(dict.fromkeys(warnings)),
    }


def _model_name(model):
    if model is None:
        return None
    normalized = str(model).strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "logistic": "logistic_regression",
        "logistic_regression": "logistic_regression",
        "linear": "linear_regression",
        "linear_regression": "linear_regression",
        "random_forest": "random_forest",
        "random_forest_classifier": "random_forest",
        "random_forest_regressor": "random_forest",
    }
    if normalized not in aliases:
        raise ValueError("Model must be a supported base model")
    return aliases[normalized]


def train_supervised_model(
    df,
    target,
    features,
    task,
    test_size=0.2,
    model=None,
):
    """Train an in-memory base supervised model with fixed SEED and return its metrics."""
    validation = validate_supervised_task(df, target, features, task)
    task = validation["task"]

    if not 0 < test_size < 1:
        raise ValueError("test_size must be between 0 and 1")

    safe_features = [column for column in features if column != target]
    if not safe_features:
        raise ValueError("At least one non-target feature is required")

    X = df[safe_features].copy()
    y = df[target].copy()
    numeric_features = [column for column in safe_features if pd.api.types.is_numeric_dtype(X[column])]
    categorical_features = [column for column in safe_features if column not in numeric_features]

    numeric_steps = [
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ]
    categorical_steps = [
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ]
    transformers = []
    if numeric_features:
        transformers.append(("numeric", Pipeline(numeric_steps), numeric_features))
    if categorical_features:
        transformers.append(("categorical", Pipeline(categorical_steps), categorical_features))
    preprocessing = ColumnTransformer(transformers)

    chosen_model = _model_name(model)
    if task == "classification":
        if chosen_model is None:
            chosen_model = "logistic_regression"
        if chosen_model not in {"logistic_regression", "random_forest"}:
            raise ValueError("Classification supports LogisticRegression or RandomForest")
        estimator = (
            LogisticRegression(max_iter=1000, random_state=SEED)
            if chosen_model == "logistic_regression"
            else RandomForestClassifier(n_estimators=100, random_state=SEED)
        )
    else:
        if chosen_model is None:
            chosen_model = "linear_regression"
        if chosen_model not in {"linear_regression", "random_forest"}:
            raise ValueError("Regression supports LinearRegression or RandomForest")
        estimator = (
            LinearRegression()
            if chosen_model == "linear_regression"
            else RandomForestRegressor(n_estimators=100, random_state=SEED)
        )

    stratify = y if task == "classification" else None
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=SEED,
        stratify=stratify,
    )
    pipeline = Pipeline([("preprocessing", preprocessing), ("model", estimator)])
    pipeline.fit(X_train, y_train)
    predictions = pipeline.predict(X_test)

    if task == "classification":
        labels = sorted(y.dropna().unique().tolist())
        metrics = {
            "accuracy": float(accuracy_score(y_test, predictions)),
            "precision": float(precision_score(y_test, predictions, average="weighted", zero_division=0)),
            "recall": float(recall_score(y_test, predictions, average="weighted", zero_division=0)),
            "f1": float(f1_score(y_test, predictions, average="weighted", zero_division=0)),
            "confusion_matrix": [
                [_json_value(item) for item in row]
                for row in confusion_matrix(y_test, predictions, labels=labels)
            ],
            "labels": [_json_value(label) for label in labels],
        }
    else:
        rmse = float(np.sqrt(mean_squared_error(y_test, predictions)))
        metrics = {
            "mae": float(mean_absolute_error(y_test, predictions)),
            "rmse": rmse,
            "r2": float(r2_score(y_test, predictions)),
        }

    metrics.update({key: value for key, value in metrics.items()})
    result = {
        "model": pipeline,
        "pipeline": pipeline,
        "task": task,
        "metrics": metrics,
        "warnings": validation["warnings"],
        "test_size": float(test_size),
        "seed": SEED,
        "train_size": len(X_train),
        "test_row_count": len(X_test),
    }
    result.update(metrics)
    return result
