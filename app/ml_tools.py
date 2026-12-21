"""Prudential base workflows for supervised machine-learning tasks."""

import math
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


def _category_value(value):
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    return str(value)


def validate_test_size(test_size):
    """Validate a train/test split proportion and return it as a float."""
    if (
        isinstance(test_size, bool)
        or not isinstance(test_size, numbers.Real)
        or not math.isfinite(float(test_size))
        or not 0 < float(test_size) < 1
    ):
        raise ValueError("test_size must be a number between 0 and 1")
    return float(test_size)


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
    test_size = validate_test_size(test_size)

    safe_features = [column for column in features if column != target]
    if not safe_features:
        raise ValueError("At least one non-target feature is required")

    X = df[safe_features].copy()
    y = df[target].copy()
    numeric_features = [column for column in safe_features if pd.api.types.is_numeric_dtype(X[column])]
    categorical_features = [column for column in safe_features if column not in numeric_features]
    feature_kinds = {
        column: ("numeric" if column in numeric_features else "categorical")
        for column in safe_features
    }
    feature_categories = {
        column: [_category_value(value) for value in pd.unique(X[column].dropna())]
        for column in categorical_features
    }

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
        "target": target,
        "features": safe_features,
        "model_name": chosen_model,
        "feature_kinds": feature_kinds,
        "feature_categories": feature_categories,
        "metrics": metrics,
        "warnings": validation["warnings"],
        "test_size": test_size,
        "seed": SEED,
        "train_size": len(X_train),
        "test_row_count": len(X_test),
    }
    result.update(metrics)
    return result


def _parse_prediction_number(feature, raw):
    if raw is None or isinstance(raw, bool) or isinstance(raw, (list, tuple, dict, set)):
        raise ValueError(f"Valeur numérique invalide pour '{feature}'")
    if isinstance(raw, numbers.Real):
        number = float(raw)
    elif isinstance(raw, str):
        cleaned = (
            raw.strip()
            .replace("\u00a0", "")
            .replace("\u202f", "")
            .replace(" ", "")
            .replace(",", ".")
        )
        if not cleaned:
            raise ValueError(f"Valeur numérique invalide pour '{feature}'")
        try:
            number = float(cleaned)
        except ValueError as error:
            raise ValueError(f"Valeur numérique invalide pour '{feature}'") from error
    else:
        raise ValueError(f"Valeur numérique invalide pour '{feature}'")
    if not math.isfinite(number):
        raise ValueError(f"Valeur numérique invalide pour '{feature}'")
    return number


def _parse_prediction_category(feature, raw, allowed_categories):
    if raw is None or isinstance(raw, (list, tuple, dict, set)):
        raise ValueError(f"Valeur catégorielle invalide pour '{feature}'")
    if not isinstance(raw, (str, bool, int, float)):
        raise ValueError(f"Valeur catégorielle invalide pour '{feature}'")
    if isinstance(raw, float) and not math.isfinite(raw):
        raise ValueError(f"Valeur catégorielle invalide pour '{feature}'")
    if isinstance(allowed_categories, (list, tuple)) and allowed_categories:
        match = None
        for candidate in allowed_categories:
            if candidate == raw and (
                isinstance(candidate, bool) == isinstance(raw, bool)
            ):
                match = candidate
                break
        if match is None:
            raise ValueError(f"Valeur inconnue pour la feature '{feature}'")
        return match
    return raw


def predict_supervised_model(result, values):
    """Predict a single row with a trained in-memory pipeline after validating inputs."""
    if not isinstance(result, dict):
        raise ValueError("Modèle entraîné invalide")
    pipeline = result.get("pipeline")
    task = result.get("task")
    features = result.get("features")
    feature_kinds = result.get("feature_kinds")
    if pipeline is None or task not in ("classification", "regression"):
        raise ValueError("Modèle entraîné invalide")
    if not isinstance(features, (list, tuple)) or not features:
        raise ValueError("Features du modèle invalides")
    if not isinstance(feature_kinds, dict):
        raise ValueError("Métadonnées des features invalides")
    if not isinstance(values, dict):
        raise ValueError("Les valeurs de prédiction doivent être un objet")

    missing = [feature for feature in features if feature not in values]
    if missing:
        raise ValueError("Features manquantes : " + ", ".join(str(f) for f in missing))
    unexpected = [key for key in values if key not in features]
    if unexpected:
        raise ValueError("Features inconnues : " + ", ".join(str(k) for k in unexpected))

    categories = result.get("feature_categories")
    if not isinstance(categories, dict):
        categories = {}
    row = {}
    for feature in features:
        kind = feature_kinds.get(feature)
        if kind == "numeric":
            row[feature] = _parse_prediction_number(feature, values[feature])
        elif kind == "categorical":
            row[feature] = _parse_prediction_category(
                feature, values[feature], categories.get(feature)
            )
        else:
            raise ValueError(f"Type de feature invalide pour '{feature}'")

    frame = pd.DataFrame([row], columns=list(features))
    try:
        predicted = pipeline.predict(frame)
    except Exception as error:
        raise ValueError(f"Prédiction impossible : {error}") from error
    if len(predicted) != 1:
        raise ValueError("Prédiction impossible : sortie inattendue")
    if task == "classification":
        prediction = _category_value(predicted[0])
    else:
        prediction = _json_value(predicted[0])
    return {"task": task, "prediction": prediction}
