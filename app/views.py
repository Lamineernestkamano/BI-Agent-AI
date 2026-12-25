import math
import numbers

import pandas as pd
import plotly.express as px
import streamlit as st

try:
    from biai_core.ai.expert_assistant import ExpertAssistant
    from biai_core.ai.expert_registry import get_expert, list_experts
    from biai_core.ai.expert_router import ExpertRouter
    from biai_core.ml.supervised import (
        predict_supervised_model,
        train_supervised_model,
        validate_test_size,
    )

    from .agent_ui import append_chat_history
except ImportError:
    from biai_core.ai.expert_assistant import ExpertAssistant
    from biai_core.ai.expert_registry import get_expert, list_experts
    from biai_core.ai.expert_router import ExpertRouter
    from biai_core.ml.supervised import (
        predict_supervised_model,
        train_supervised_model,
        validate_test_size,
    )

    from agent_ui import append_chat_history


ML_TASK_LABELS = {
    "classification": "Classification",
    "regression": "Régression",
}

ML_MODEL_OPTIONS = {
    "classification": (
        {"value": "logistic_regression", "label": "Régression logistique"},
        {"value": "random_forest", "label": "Forêt aléatoire (RandomForest)"},
    ),
    "regression": (
        {"value": "linear_regression", "label": "Régression linéaire"},
        {"value": "random_forest", "label": "Forêt aléatoire (RandomForest)"},
    ),
}

ML_METRIC_LABELS = {
    "classification": (
        ("accuracy", "Accuracy"),
        ("precision", "Précision (pondérée)"),
        ("recall", "Rappel (pondéré)"),
        ("f1", "F1 (pondéré)"),
    ),
    "regression": (
        ("mae", "MAE"),
        ("rmse", "RMSE"),
        ("r2", "R²"),
    ),
}

ML_LIMITS = (
    "Modèle entraîné conservé uniquement en mémoire de session ; aucune "
    "persistance permanente ni export n’est disponible dans cette version. "
    "Résultats destinés à l’exploration, pas à la production."
)


EXPERT_LABELS = {
    "data_analyst": "Analyst",
    "data_scientist": "Data Scientist",
    "machine_learning": "Machine Learning",
    "data_quality": "Qualité",
    "business_intelligence": "BI",
    "statistics": "Statistique",
}


def expert_cards():
    """Return presentation-ready cards for all registered experts."""
    cards = []
    for expert in list_experts():
        cards.append({
            "id": expert["id"],
            "label": EXPERT_LABELS.get(expert["id"], expert["id"]),
            "description": expert["description"],
            "examples": list(expert["examples"]),
            "allowed_tools": list(expert["allowed_tools"]),
        })
    return cards


def select_expert(expert_id):
    """Return a detached expert record for a valid selection, else None."""
    return get_expert(expert_id)


def _task_key(task):
    if not isinstance(task, str):
        raise ValueError("Tâche non supportée : choisissez classification ou régression.")
    normalized = task.strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "classifier": "classification",
        "classification": "classification",
        "regressor": "regression",
        "regression": "regression",
    }
    if normalized not in aliases:
        raise ValueError("Tâche non supportée : choisissez classification ou régression.")
    return aliases[normalized]


def ml_model_options(task):
    """Return the bounded model choices allowed for a supervised task."""
    normalized_task = _task_key(task)
    return [dict(option) for option in ML_MODEL_OPTIONS[normalized_task]]


def confirm_and_train_model(
    df,
    target,
    features,
    task,
    test_size=0.2,
    model=None,
    confirmed=False,
):
    """Train only after an explicit user confirmation, then return the result."""
    if confirmed is not True:
        raise ValueError("Confirmation explicite requise avant l'entraînement.")
    if not isinstance(features, (list, tuple)):
        raise ValueError("Les features doivent être une liste.")
    validated_test_size = validate_test_size(test_size)
    normalized_task = _task_key(task)
    return train_supervised_model(
        df,
        target,
        list(features),
        normalized_task,
        test_size=validated_test_size,
        model=model,
    )


def format_ml_result(result):
    """Build a presentation-ready view of a trained model result."""
    if not isinstance(result, dict):
        raise ValueError("Résultat de modèle invalide.")
    task = _task_key(result.get("task"))
    metrics = result.get("metrics")
    if not isinstance(metrics, dict):
        raise ValueError("Métriques du modèle invalides.")
    metric_rows = [
        (label, metrics.get(key))
        for key, label in ML_METRIC_LABELS[task]
    ]
    if task == "classification":
        confusion = metrics.get("confusion_matrix")
        labels = list(metrics.get("labels") or [])
    else:
        confusion = None
        labels = []
    return {
        "task": task,
        "task_label": ML_TASK_LABELS[task],
        "model": result.get("model_name"),
        "target": result.get("target"),
        "features": list(result.get("features") or []),
        "feature_kinds": dict(result.get("feature_kinds") or {}),
        "test_size": result.get("test_size"),
        "seed": result.get("seed"),
        "train_size": result.get("train_size"),
        "test_row_count": result.get("test_row_count"),
        "metric_rows": metric_rows,
        "confusion_matrix": confusion,
        "labels": labels,
        "warnings": list(result.get("warnings") or []),
        "limits": ML_LIMITS,
    }


def format_expert_result(result):
    """Format an expert AgentResult for display in chat history."""
    error = getattr(result, "error", "")
    if error:
        return f"Erreur : {error}"
    answer = getattr(result, "answer", "") or ""
    tool_calls = getattr(result, "tool_calls", None) or []
    names = [
        call.get("tool")
        for call in tool_calls
        if isinstance(call, dict) and call.get("tool")
    ]
    if names:
        answer = (answer + "\n\nOutils utilisés : " + ", ".join(names)).strip()
    return answer


def build_expert_exchange(question, history, assistant_factory, append_history):
    """Run one expert exchange update without mutating the provided history."""
    updated = append_history(history, {"role": "user", "content": question})
    previous = list(updated)[:-1]
    try:
        result = assistant_factory().answer(question, previous)
    except Exception as error:
        return append_history(
            updated,
            {"role": "assistant", "content": f"Erreur : {error}"},
        )
    return append_history(
        updated,
        {"role": "assistant", "content": format_expert_result(result)},
    )


def _manual_route(reason, suggestions=None):
    allowed_ids = [expert["id"] for expert in list_experts()]
    if isinstance(suggestions, (list, tuple)):
        safe_suggestions = [
            expert_id
            for expert_id in suggestions
            if isinstance(expert_id, str) and expert_id in allowed_ids
        ]
    else:
        safe_suggestions = []
    if not safe_suggestions:
        safe_suggestions = allowed_ids
    return {
        "expert_id": None,
        "source": "manual",
        "reason": reason or "Sélectionnez un expert manuellement.",
        "suggestions": safe_suggestions,
    }


def route_expert_question(question, router=None, manual_expert=None):
    """Route a question to an allowed expert, or fall back to manual selection."""
    if manual_expert is not None:
        expert = select_expert(manual_expert)
        if expert is None:
            return _manual_route("Expert sélectionné non autorisé.")
        return {
            "expert_id": expert["id"],
            "source": "manual",
            "reason": "Expert sélectionné manuellement.",
        }

    if not isinstance(question, str) or not question.strip():
        return _manual_route(
            "Saisissez une question pour proposer un expert."
        )

    if router is None:
        router = ExpertRouter()
    try:
        route = router.route(question)
    except Exception:
        return _manual_route(
            "Le routage Ollama est indisponible ; choisissez un expert manuellement."
        )

    if not isinstance(route, dict):
        return _manual_route(
            "Réponse de routage invalide ; choisissez un expert manuellement."
        )

    expert_id = route.get("expert_id")
    if not isinstance(expert_id, str) or select_expert(expert_id) is None:
        reason = route.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            reason = (
                "Aucun expert autorisé n’a été identifié ; choisissez un expert "
                "manuellement."
            )
        return _manual_route(reason, route.get("suggestions"))

    source = route.get("source")
    if not isinstance(source, str) or not source:
        source = "ollama"
    reason = route.get("reason")
    if not isinstance(reason, str):
        reason = ""
    return {
        "expert_id": expert_id,
        "source": source,
        "reason": reason,
    }


def _format_metric_value(value):
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, numbers.Real):
        return f"{float(value):.3f}"
    if value is None:
        return "—"
    return str(value)


def render_ml_prediction_form(result):
    if not isinstance(result, dict):
        return
    features = list(result.get("features") or [])
    feature_kinds = result.get("feature_kinds") or {}
    categories = result.get("feature_categories") or {}
    target = result.get("target")
    if not features or not isinstance(feature_kinds, dict):
        return

    st.subheader("Prédiction sur saisie")
    st.caption(
        "Saisissez une valeur pour chaque feature du modèle entraîné. "
        "Les nombres décimaux avec virgule sont acceptés."
    )
    model_token = id(result)
    values = {}
    for feature in features:
        kind = feature_kinds.get(feature)
        allowed_categories = categories.get(feature) if isinstance(categories, dict) else None
        if (
            kind == "categorical"
            and isinstance(allowed_categories, (list, tuple))
            and allowed_categories
        ):
            values[feature] = st.selectbox(
                f"{feature} (catégorie)",
                list(allowed_categories),
                format_func=str,
                key=f"ml_predict_category_{model_token}_{feature}",
            )
        else:
            label = f"{feature} ({'numérique' if kind == 'numeric' else 'catégorie'})"
            values[feature] = st.text_input(
                label,
                key=f"ml_predict_text_{model_token}_{target}_{feature}",
            )

    if st.button("Prédire", key="ml_predict_button"):
        try:
            prediction = predict_supervised_model(result, values)
        except Exception as error:
            st.error(str(error))
        else:
            st.success(f"Prédiction : {prediction['prediction']}")


def render_ml_training_form(df, ml_result=None, on_ml_result_change=None):
    st.subheader("Entraînement supervisé (Machine Learning)")
    st.caption(
        "Choisissez explicitement la cible, les features, la part de test et le "
        "modèle, puis confirmez l’entraînement. Aucune donnée n’est modifiée et "
        "aucun modèle n’est enregistré hors de la session."
    )
    columns = list(df.columns)
    if not columns:
        st.info("Aucune colonne disponible pour l’entraînement.")
        return
    if on_ml_result_change is None:
        on_ml_result_change = lambda result: None

    task = st.selectbox(
        "Tâche supervisée",
        ["classification", "regression"],
        format_func=lambda value: ML_TASK_LABELS.get(value, value),
        key="ml_task",
    )
    target = st.selectbox("Colonne cible (target)", columns, key="ml_target")
    feature_choices = [column for column in columns if column != target]
    features = st.multiselect(
        "Colonnes features",
        feature_choices,
        key=f"ml_features_{target}",
        help="Sélectionnez une ou plusieurs colonnes explicatives.",
    )
    test_size = st.slider(
        "Part du test (test_size)",
        min_value=0.05,
        max_value=0.5,
        value=0.2,
        step=0.05,
        key="ml_test_size",
    )
    model_options = ml_model_options(task)
    model_labels = {option["value"]: option["label"] for option in model_options}
    model = st.selectbox(
        "Modèle de base",
        [option["value"] for option in model_options],
        format_func=lambda value: model_labels.get(value, value),
        key=f"ml_model_{task}",
    )
    st.caption(
        f"Paramètres : task={task}, target={target}, "
        f"features={', '.join(features) if features else 'aucune'}, "
        f"test_size={test_size:.2f}, modèle={model}, seed=42."
    )
    confirmed = st.checkbox(
        "Je confirme l’entraînement supervisé avec ces paramètres",
        key="ml_confirm",
    )

    trained_now = None
    if st.button("Entraîner le modèle", key="ml_train_button"):
        try:
            trained_now = confirm_and_train_model(
                df,
                target,
                features,
                task,
                test_size=test_size,
                model=model,
                confirmed=confirmed,
            )
        except Exception as error:
            st.error(str(error))
        else:
            on_ml_result_change(trained_now)
            st.success("Modèle entraîné en mémoire de session.")

    result_to_show = trained_now if trained_now is not None else ml_result
    if result_to_show is None:
        return

    try:
        view = format_ml_result(result_to_show)
    except Exception as error:
        st.error(str(error))
        return

    st.subheader("Résultat de l’entraînement")
    st.caption(
        f"{view['task_label']} · cible : {view['target']} · features : "
        f"{', '.join(view['features'])} · modèle : {view['model']} · "
        f"split : {view['train_size']} entraînement / {view['test_row_count']} test "
        f"(test_size={view['test_size']}, seed={view['seed']})"
    )
    metric_count = max(1, len(view["metric_rows"]))
    metric_columns = st.columns(metric_count)
    for index, (label, value) in enumerate(view["metric_rows"]):
        metric_columns[index % metric_count].metric(
            label,
            _format_metric_value(value),
        )
    if view["confusion_matrix"] is not None:
        labels = [str(label) for label in view["labels"]]
        st.write("Matrice de confusion")
        st.dataframe(
            pd.DataFrame(
                view["confusion_matrix"],
                index=labels,
                columns=labels,
            ),
            use_container_width=True,
        )
    for warning in view["warnings"]:
        st.warning(warning)
    st.info(view["limits"])
    render_ml_prediction_form(result_to_show)


def render_experts_view(
    df: pd.DataFrame,
    router=None,
    ollama_client=None,
    expert_histories=None,
    on_expert_history_change=None,
    ml_result=None,
    on_ml_result_change=None,
):
    st.header("Experts")
    st.caption(
        f"Données de la session : {len(df)} lignes, {len(df.columns)} colonnes. "
        "Choisissez un expert ou laissez le routeur en proposer un."
    )

    cards = expert_cards()
    columns = st.columns(2)
    for index, card in enumerate(cards):
        with columns[index % 2]:
            with st.container(border=True):
                st.subheader(f"{card['label']} · {card['id']}")
                st.write(card["description"])
                st.caption("Exemples : " + " · ".join(card["examples"]))
                st.caption("Outils autorisés : " + ", ".join(card["allowed_tools"]))

    expert_ids = [card["id"] for card in cards]
    selected_id = st.selectbox(
        "Choisir un expert",
        expert_ids,
        format_func=lambda expert_id: (
            f"{EXPERT_LABELS.get(expert_id, expert_id)} ({expert_id})"
        ),
        key="experts_selected_expert",
    )
    selected_expert = select_expert(selected_id)
    if selected_expert is None:
        return
    st.info(
        f"Expert sélectionné : {selected_expert['id']} — "
        f"{selected_expert['description']}"
    )

    histories = expert_histories if isinstance(expert_histories, dict) else {}
    if on_expert_history_change is None:
        on_expert_history_change = lambda expert_id, history: None
    selected_label = EXPERT_LABELS.get(selected_id, selected_id)
    history = list(histories.get(selected_id, []))

    st.subheader(f"Échanger avec l’expert {selected_label}")
    st.caption(
        "Outils autorisés : " + ", ".join(selected_expert["allowed_tools"])
    )

    def _submit(question):
        updated = build_expert_exchange(
            question,
            history,
            lambda: ExpertAssistant(df, selected_id, ollama_client),
            append_chat_history,
        )
        on_expert_history_change(selected_id, updated)
        st.rerun()

    for index, example in enumerate(selected_expert["examples"]):
        if st.button(example, key=f"expert_example_{selected_id}_{index}"):
            _submit(example)

    for message in history:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    question = st.chat_input(
        f"Posez une question à l’expert {selected_label}",
        key=f"expert_chat_input_{selected_id}",
    )
    if question:
        _submit(question)

    if selected_id == "machine_learning":
        render_ml_training_form(
            df,
            ml_result=ml_result,
            on_ml_result_change=on_ml_result_change,
        )

    st.subheader("Proposer un expert pour une question")
    routing_question = st.text_input(
        "Question à router",
        key="experts_routing_question",
        placeholder="Ex. : Quelles colonnes contiennent des valeurs manquantes ?",
    )
    if st.button("Proposer un expert", key="experts_route_button"):
        route = route_expert_question(routing_question, router=router)
        if route["expert_id"] is None:
            st.warning(route["reason"])
            labels = [
                f"{EXPERT_LABELS.get(candidate, candidate)} ({candidate})"
                for candidate in route["suggestions"]
            ]
            st.write("Experts disponibles : " + ", ".join(labels))
        else:
            expert = select_expert(route["expert_id"])
            st.success(
                f"Expert proposé : {expert['id']} — "
                f"{route['reason'] or 'Routage validé.'}"
            )
            st.caption(
                "Outils autorisés : " + ", ".join(expert["allowed_tools"])
            )


def render_visualizations_view(df: pd.DataFrame, recommendations: list):
    st.header("Visualisations")

    if not recommendations:
        st.info("Aucune visualisation adaptée n’a été trouvée pour les types de colonnes actuels.")
        return

    st.caption("Diagrammes proposés automatiquement à partir des types de colonnes.")
    for index, recommendation in enumerate(recommendations):
        chart_type = recommendation["chart_type"]
        columns = recommendation["columns"]
        st.markdown(
            '<div class="section-card">',
            unsafe_allow_html=True,
        )
        st.subheader(f"Suggestion {index + 1}")
        st.write(recommendation["reason"])

        if chart_type == "histogram":
            options = ["Histogramme", "Boîte"]
        elif chart_type == "scatter":
            options = ["Nuage de points", "Lignes"]
        elif chart_type == "timeline":
            options = ["Lignes temporelles", "Nuage de points temporel"]
        elif chart_type in ("bar", "bar_top10"):
            options = ["Barres", "Secteurs"]
        else:
            options = [chart_type]
        choice = st.selectbox(
            "Type de diagramme",
            options,
            key=f"chart_type_{index}",
        )

        try:
            if choice == "Histogramme" or (chart_type == "histogram" and choice == "Historique"):
                fig = px.histogram(df, x=columns[0])
            elif choice == "Boîte":
                fig = px.box(df, y=columns[0])
            elif choice == "Nuage de points":
                fig = px.scatter(df, x=columns[0], y=columns[1])
            elif choice == "Lignes":
                fig = px.line(df, x=columns[0], y=columns[1])
            elif chart_type == "timeline" and choice == "Lignes temporelles":
                timeline_df = df[[columns[0], columns[1]]].copy()
                timeline_df[columns[0]] = pd.to_datetime(
                    timeline_df[columns[0]], errors="coerce"
                )
                fig = px.line(
                    timeline_df.sort_values(columns[0]),
                    x=columns[0],
                    y=columns[1],
                )
            elif chart_type == "timeline" and choice == "Nuage de points temporel":
                timeline_df = df[[columns[0], columns[1]]].copy()
                timeline_df[columns[0]] = pd.to_datetime(
                    timeline_df[columns[0]], errors="coerce"
                )
                fig = px.scatter(
                    timeline_df.sort_values(columns[0]),
                    x=columns[0],
                    y=columns[1],
                )
            elif chart_type == "bar_top10" and choice == "Barres":
                counts = (
                    df[columns[0]]
                    .fillna("Non renseigné")
                    .value_counts()
                    .head(10)
                    .rename_axis(columns[0])
                    .reset_index(name="Nombre")
                )
                fig = px.bar(counts, x=columns[0], y="Nombre")
            elif choice == "Secteurs":
                counts = (
                    df[columns[0]]
                    .fillna("Non renseigné")
                    .value_counts()
                    .reset_index()
                )
                counts.columns = [columns[0], "Nombre"]
                fig = px.pie(counts, names=columns[0], values="Nombre")
            else:
                counts = (
                    df[columns[0]]
                    .fillna("Non renseigné")
                    .value_counts()
                    .reset_index()
                )
                counts.columns = [columns[0], "Nombre"]
                fig = px.bar(counts, x=columns[0], y="Nombre")
            st.plotly_chart(fig, use_container_width=True)
        except Exception as error:
            st.error(f"Impossible de construire ce diagramme : {error}")
        st.markdown("</div>", unsafe_allow_html=True)


def render_assistant_view(
    df,
    questions,
    history,
    agent_factory,
    append_history,
    on_history_change,
):
    st.header("Assistant")
    st.write("Posez une question sur le fichier ou utilisez une suggestion.")

    for question in questions:
        if st.button(question, key=f"suggested_{question}", use_container_width=True):
            history = append_history(history, {"role": "user", "content": question})
            on_history_change(history)
            _run_agent_question(
                question,
                history,
                agent_factory,
                append_history,
                on_history_change,
            )
            st.rerun()

    for message in history:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    question = st.chat_input("Posez une question sur les données importées")
    if question:
        history = append_history(history, {"role": "user", "content": question})
        on_history_change(history)
        _run_agent_question(
            question,
            history,
            agent_factory,
            append_history,
            on_history_change,
        )
        st.rerun()


def _run_agent_question(
    question,
    history,
    agent_factory,
    append_history,
    on_history_change,
):
    try:
        result = agent_factory().answer(question, history[:-1])
    except Exception as error:
        on_history_change(append_history(
            history,
            {"role": "assistant", "content": f"Erreur : {error}"},
        ))
        return

    if result.error:
        content = f"Erreur : {result.error}"
    else:
        content = result.answer
        if result.tool_calls:
            content += "\n\nOutils utilisés : " + ", ".join(
                call["tool"] for call in result.tool_calls
            )
    on_history_change(append_history(
        history,
        {"role": "assistant", "content": content},
    ))
