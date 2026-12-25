"""Registry for the specialist experts exposed by the application."""

from copy import deepcopy


EXPERTS = {
    "data_analyst": {
        "id": "data_analyst",
        "name": "data_analyst",
        "description": "Summaries, profiles, aggregations, and bounded filters.",
        "examples": [
            "Summarize this dataset.",
            "Aggregate revenue by region.",
        ],
        "allowed_tools": [
            "dataset_profile",
            "numeric_summary",
            "categorical_summary",
            "aggregate",
            "filter",
        ],
    },
    "data_scientist": {
        "id": "data_scientist",
        "name": "data_scientist",
        "description": "Correlations, descriptive hypotheses, segmentation, and analysis preparation.",
        "examples": [
            "Find the strongest correlations.",
            "Prepare segments for analysis.",
        ],
        "allowed_tools": [
            "correlation_summary",
            "descriptive_statistics",
            "normality_test",
        ],
    },
    "machine_learning": {
        "id": "machine_learning",
        "name": "machine_learning",
        "description": "Explicit basic supervised classification and regression workflows.",
        "examples": [
            "Train a classification model.",
            "Evaluate a regression workflow.",
        ],
        "allowed_tools": [
            "validate_supervised_task",
            "train_supervised_model",
            "predict",
        ],
    },
    "data_quality": {
        "id": "data_quality",
        "name": "data_quality",
        "description": "Missing values, duplicates, outliers, and preparation recommendations.",
        "examples": [
            "Check data quality.",
            "Find duplicate and missing records.",
        ],
        "allowed_tools": [
            "missing_summary",
            "duplicate_summary",
            "outliers",
            "unused_columns",
            "quality_recommendations",
        ],
    },
    "business_intelligence": {
        "id": "business_intelligence",
        "name": "business_intelligence",
        "description": "Business aggregations and visualization recommendations.",
        "examples": [
            "Which chart should I use?",
            "Summarize sales by month.",
        ],
        "allowed_tools": [
            "chart_recommendations",
            "aggregate",
            "dashboard_metrics",
        ],
    },
    "statistics": {
        "id": "statistics",
        "name": "statistics",
        "description": "Descriptive statistics, correlations, and safe bounded tests.",
        "examples": [
            "Describe numeric columns.",
            "Test whether two variables are related.",
        ],
        "allowed_tools": [
            "descriptive_statistics",
            "correlation_summary",
            "normality_test",
            "safe_statistical_test",
        ],
    },
}

# Public aliases make the catalogue convenient for callers using either name.
EXPERT_REGISTRY = EXPERTS


def get_expert(expert_id):
    """Return an expert record, or None when the identifier is unknown."""
    if not isinstance(expert_id, str):
        return None
    expert = EXPERTS.get(expert_id)
    return deepcopy(expert) if expert is not None else None


def list_experts():
    """Return expert records in deterministic registry order."""
    return [deepcopy(EXPERTS[expert_id]) for expert_id in EXPERTS]
