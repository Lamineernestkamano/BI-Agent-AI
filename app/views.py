import pandas as pd
import plotly.express as px
import streamlit as st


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
