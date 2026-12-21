import pandas as pd


def recommend_charts(df: pd.DataFrame, limit: int = 3) -> list:
    recommendations = []
    numeric_columns = df.select_dtypes(include="number").columns.tolist()

    date_columns = df.select_dtypes(include=["datetime", "datetimetz"]).columns.tolist()
    for column in df.select_dtypes(include=["object", "string"]).columns:
        values = df[column].replace("", pd.NA).dropna()
        if values.empty:
            continue
        try:
            parsed = pd.to_datetime(values, errors="coerce", format="mixed")
        except (TypeError, ValueError):
            parsed = pd.to_datetime(values, errors="coerce")
        if parsed.notna().mean() >= 0.8:
            date_columns.append(column)

    for date_column in date_columns:
        for numeric_column in numeric_columns[:1]:
            recommendations.append({
                "chart_type": "timeline",
                "columns": [date_column, numeric_column],
                "reason": (
                    f"{date_column} est détectée comme temporelle et peut être "
                    f"tracée avec {numeric_column}."
                ),
            })

    if len(numeric_columns) >= 2:
        recommendations.append({
            "chart_type": "scatter",
            "columns": numeric_columns[:2],
            "reason": "Deux variables numériques permettent d’observer leur relation.",
        })

    for column in numeric_columns[:2]:
        values = df[column].dropna()
        if values.nunique() >= 2:
            recommendations.append({
                "chart_type": "histogram",
                "columns": [column],
                "reason": f"{column} est numérique et sa distribution peut être représentée.",
            })

    categorical_columns = df.select_dtypes(
        include=["object", "string", "category"]
    ).columns

    for column in categorical_columns:
        if column in date_columns:
            continue
        values = df[column].replace("", pd.NA).dropna()
        if values.empty:
            continue

        unique_count = int(values.nunique())
        unique_ratio = unique_count / len(values)
        if unique_count <= 20 and unique_ratio <= 0.5:
            recommendations.append({
                "chart_type": "bar",
                "columns": [column],
                "reason": (
                    f"{column} contient {unique_count} valeurs uniques sur "
                    f"{len(values)} valeurs renseignées, une cardinalité lisible."
                ),
            })
        elif unique_count > 20 or unique_ratio > 0.5:
            recommendations.append({
                "chart_type": "bar_top10",
                "columns": [column],
                "reason": (
                    f"{column} a une forte cardinalité "
                    f"({unique_count} valeurs uniques); le Top 10 est recommandé."
                ),
            })

    unique = []
    for recommendation in recommendations:
        key = (recommendation["chart_type"], tuple(recommendation["columns"]))
        if key not in [(item["chart_type"], tuple(item["columns"])) for item in unique]:
            unique.append(recommendation)

    return unique[:max(0, min(limit, 3))]
