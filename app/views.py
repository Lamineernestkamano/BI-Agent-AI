import pandas as pd
import plotly.express as px
import streamlit as st

try:
    from .expert_registry import get_expert, list_experts
    from .expert_router import ExpertRouter
except ImportError:
    from expert_registry import get_expert, list_experts
    from expert_router import ExpertRouter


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


def render_experts_view(df: pd.DataFrame, router=None):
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
    if selected_expert is not None:
        st.info(
            f"Expert sélectionné : {selected_expert['id']} — "
            f"{selected_expert['description']}"
        )

    st.subheader("Proposer un expert pour une question")
    question = st.text_input(
        "Question à router",
        key="experts_routing_question",
        placeholder="Ex. : Quelles colonnes contiennent des valeurs manquantes ?",
    )
    if st.button("Proposer un expert", key="experts_route_button"):
        route = route_expert_question(question, router=router)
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
