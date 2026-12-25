import hashlib
import os

import pandas as pd
import streamlit as st

try:
    from biai_core.ai.agent import DataAnalysisAgent
    from biai_core.ai.agent_tools import ToolRegistry
    from biai_core.ai.expert_router import ExpertRouter
    from biai_core.ai.ollama_client import OllamaClient
    from biai_core.analytics.chart_recommender import recommend_charts
    from biai_core.analytics.question_recommender import recommend_questions
    from biai_core.datasets.analyzer import (
        calculate_quality_score,
        detect_invalid_values,
        detect_numeric_text_columns,
        detect_useless_columns,
        fill_missing_values,
        load_dataset,
        summarize_immediate_diagnostics,
    )

    from .agent_ui import append_chat_history
    from .session_storage import (
        cleanup_expired_sessions,
        clear_session,
        get_or_create_session_id,
        get_session_dir,
        load_session,
        save_session,
    )
    from .ui_shell import render_sidebar, render_app_header
    from .views import (
        render_assistant_view,
        render_experts_view,
        render_visualizations_view,
    )
except ImportError:
    from biai_core.ai.agent import DataAnalysisAgent
    from biai_core.ai.agent_tools import ToolRegistry
    from biai_core.ai.expert_router import ExpertRouter
    from biai_core.ai.ollama_client import OllamaClient
    from biai_core.analytics.chart_recommender import recommend_charts
    from biai_core.analytics.question_recommender import recommend_questions
    from biai_core.datasets.analyzer import (
        calculate_quality_score,
        detect_invalid_values,
        detect_numeric_text_columns,
        detect_useless_columns,
        fill_missing_values,
        load_dataset,
        summarize_immediate_diagnostics,
    )

    from agent_ui import append_chat_history
    from session_storage import (
        cleanup_expired_sessions,
        clear_session,
        get_or_create_session_id,
        get_session_dir,
        load_session,
        save_session,
    )
    from ui_shell import render_sidebar, render_app_header
    from views import (
        render_assistant_view,
        render_experts_view,
        render_visualizations_view,
    )


st.set_page_config(
    page_title="BI Agent AI",
    page_icon="📊",
    layout="wide",
)


def inject_styles():
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"] { background: #101828; }
        [data-testid="stSidebar"] * { color: #f2f4f7; }
        [data-testid="stSidebar"] [data-baseweb="radio"] label { padding: 8px 10px; border-radius: 8px; }
        .app-header { padding: 8px 0 18px 0; }
        .app-header h1 { margin-bottom: 2px; }
        .kpi-card { background: #fff; border: 1px solid #eaecf0; border-radius: 14px; padding: 16px; box-shadow: 0 1px 3px rgba(16,24,40,.08); }
        .kpi-card .label { color: #667085; font-size: 13px; }
        .kpi-card .value { color: #101828; font-size: 28px; font-weight: 700; }
        .section-card { background: #fff; border: 1px solid #eaecf0; border-radius: 14px; padding: 18px; margin-bottom: 16px; }
        </style>
        """,
        unsafe_allow_html=True,
    )


inject_styles()
cleanup_expired_sessions()
session_id = get_or_create_session_id()

for key, default in {
    "original_df": None,
    "working_df": None,
    "pending_df": None,
    "file_hash": None,
    "uploaded_filename": None,
    "agent_chat_history": [],
    "agent_file_hash": None,
    "expert_histories": {},
    "expert_ml_result": None,
    "uploader_version": 0,
}.items():
    st.session_state.setdefault(key, default)

st.session_state.setdefault("session_restored", False)
if not st.session_state["session_restored"]:
    saved_data = load_session(session_id)
    if saved_data is not None:
        for key in [
            "original_df",
            "working_df",
            "pending_df",
            "file_hash",
            "uploaded_filename",
        ]:
            st.session_state[key] = saved_data.get(key)
    st.session_state["session_restored"] = True

view = render_sidebar()
render_app_header(
    "BI Agent AI",
    "Analyse locale, visualisations adaptées et assistant sur vos données",
)

if st.sidebar.button("Terminer la session"):
    clear_session(session_id)
    for key in [
        "original_df",
        "working_df",
        "pending_df",
        "file_hash",
        "uploaded_filename",
        "agent_chat_history",
        "agent_file_hash",
        "expert_histories",
        "expert_ml_result",
        "session_restored",
    ]:
        if key == "agent_chat_history":
            st.session_state[key] = []
        elif key == "expert_histories":
            st.session_state[key] = {}
        else:
            st.session_state[key] = None
    st.session_state["uploader_version"] += 1
    if "sid" in st.query_params:
        del st.query_params["sid"]
    st.session_state["session_restored"] = False
    st.rerun()

if view == "Import":
    st.header("Importer un fichier")
    uploaded_file = st.file_uploader(
        "CSV ou Excel",
        type=["csv", "xlsx"],
        key=f"application_uploader_{st.session_state['uploader_version']}",
    )
    if uploaded_file is not None:
        file_hash = hashlib.sha256(uploaded_file.getvalue()).hexdigest()
        if st.session_state["file_hash"] != file_hash:
            try:
                loaded_df = load_dataset(uploaded_file)
                st.session_state["original_df"] = loaded_df.copy(deep=True)
                st.session_state["working_df"] = loaded_df.copy(deep=True)
                st.session_state["pending_df"] = None
                st.session_state["file_hash"] = file_hash
                st.session_state["uploaded_filename"] = uploaded_file.name
                st.session_state["agent_chat_history"] = []
                st.session_state["agent_file_hash"] = file_hash
                st.session_state["expert_histories"] = {}
                st.session_state["expert_ml_result"] = None
                st.success(f"Fichier chargé : {uploaded_file.name}")
            except Exception as error:
                st.error(str(error))
    st.stop()
elif st.session_state["working_df"] is None:
    st.info("Importez un fichier depuis la page Import pour commencer.")
    st.stop()

df = st.session_state["working_df"]
diagnostics = summarize_immediate_diagnostics(df)

if view == "Vue d’ensemble":
    st.header("Vue d’ensemble")
    missing_count = diagnostics["missing_count"]
    kpis = [
        ("Fichier", st.session_state["uploaded_filename"] or "—"),
        ("Lignes", f"{len(df):,}".replace(",", " ")),
        ("Colonnes", len(df.columns)),
        ("Valeurs manquantes", missing_count),
        ("Doublons", diagnostics["duplicate_count"]),
        ("Valeurs aberrantes", diagnostics["outlier_count"]),
    ]
    columns = st.columns(3)
    for index, (label, value) in enumerate(kpis):
        with columns[index % 3]:
            st.markdown(
                f'<div class="kpi-card"><div class="label">{label}</div>'
                f'<div class="value">{value}</div></div>',
                unsafe_allow_html=True,
            )
    st.subheader("Aperçu des données")
    st.dataframe(df.head(100), use_container_width=True)

elif view == "Qualité":
    st.header("Qualité des données")
    quality = calculate_quality_score(df)
    score_columns = st.columns(3)
    score_columns[0].metric("Score global", f"{quality['overall_score']} %")
    score_columns[1].metric("Complétude", f"{quality['completeness_score']} %")
    score_columns[2].metric("Unicité", f"{quality['uniqueness_score']} %")

    quality_columns = st.columns(3)
    quality_columns[0].metric("Valeurs manquantes", diagnostics["missing_count"])
    quality_columns[1].metric("Doublons", diagnostics["duplicate_count"])
    quality_columns[2].metric("Valeurs aberrantes", diagnostics["outlier_count"])

    invalid_results = detect_invalid_values(df)
    if invalid_results:
        with st.expander("Valeurs numériques négatives"):
            st.dataframe(pd.DataFrame(invalid_results), use_container_width=True)

    numeric_text = detect_numeric_text_columns(df)
    if numeric_text:
        with st.expander("Nombres stockés en texte"):
            st.dataframe(pd.DataFrame(numeric_text), use_container_width=True)

    useless_columns = detect_useless_columns(df)
    if useless_columns:
        with st.expander("Colonnes à examiner"):
            st.dataframe(pd.DataFrame(useless_columns), use_container_width=True)

    with st.expander("Valeurs manquantes par colonne"):
        if diagnostics["missing_by_column"]:
            st.dataframe(pd.DataFrame([
                {"column": column, "missing_count": count}
                for column, count in diagnostics["missing_by_column"].items()
            ]), use_container_width=True)
        else:
            st.success("Aucune valeur manquante détectée.")

    with st.expander("Doublons"):
        if diagnostics["duplicate_rows"]:
            st.dataframe(pd.DataFrame(diagnostics["duplicate_rows"]), use_container_width=True)
        else:
            st.success("Aucun doublon détecté.")

    with st.expander("Valeurs aberrantes"):
        if diagnostics["outlier_details"]:
            st.dataframe(pd.DataFrame(diagnostics["outlier_details"]), use_container_width=True)
        else:
            st.success("Aucune valeur aberrante détectée.")

    st.subheader("Préparation rapide")
    missing_columns = df.columns[df.isnull().any()].tolist()
    if missing_columns:
        column = st.selectbox("Colonne avec valeurs manquantes", missing_columns)
        strategy_label = st.selectbox(
            "Méthode",
            ["Moyenne", "Médiane", "Mode", "Valeur personnalisée"],
        )
        strategy = {
            "Moyenne": "mean",
            "Médiane": "median",
            "Mode": "mode",
            "Valeur personnalisée": "value",
        }[strategy_label]
        custom_value = None
        if strategy == "value":
            custom_value = st.text_input("Valeur de remplacement")
        if st.button("Prévisualiser"):
            try:
                st.session_state["pending_df"] = fill_missing_values(
                    df, column, strategy, custom_value
                )
            except Exception as error:
                st.error(str(error))
        if st.session_state["pending_df"] is not None:
            st.dataframe(st.session_state["pending_df"].head(100), use_container_width=True)
            if st.button("Appliquer"):
                st.session_state["working_df"] = st.session_state["pending_df"].copy(deep=True)
                st.session_state["pending_df"] = None
                st.session_state["expert_ml_result"] = None
                st.rerun()
    if st.button("Restaurer les données originales"):
        st.session_state["working_df"] = st.session_state["original_df"].copy(deep=True)
        st.session_state["pending_df"] = None
        st.session_state["expert_ml_result"] = None
        st.rerun()

elif view == "Visualisations":
    render_visualizations_view(df, recommend_charts(df))

elif view == "Experts":
    ollama_url = st.text_input(
        "URL Ollama (routage)",
        value=os.getenv("OLLAMA_URL", "http://localhost:11434"),
        key="experts_ollama_url",
    )
    ollama_model = st.text_input(
        "Modèle Ollama (routage)",
        value=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
        key="experts_ollama_model",
    )
    try:
        ollama_client = OllamaClient(
            url=ollama_url,
            model=ollama_model,
        )
    except ValueError as error:
        st.warning(f"Client Ollama invalide : {error}")
        ollama_client = None
    router = ExpertRouter(ollama_client) if ollama_client is not None else ExpertRouter()
    render_experts_view(
        df,
        router=router,
        ollama_client=ollama_client,
        expert_histories=st.session_state["expert_histories"],
        on_expert_history_change=lambda expert_id, history: (
            st.session_state.__setitem__(
                "expert_histories",
                {
                    **st.session_state["expert_histories"],
                    expert_id: list(history),
                },
            )
        ),
        ml_result=st.session_state["expert_ml_result"],
        on_ml_result_change=lambda result: st.session_state.__setitem__(
            "expert_ml_result", result
        ),
    )

elif view == "Assistant":
    if st.session_state["agent_file_hash"] != st.session_state["file_hash"]:
        st.session_state["agent_chat_history"] = []
        st.session_state["agent_file_hash"] = st.session_state["file_hash"]

    ollama_url = st.text_input(
        "URL Ollama",
        value=os.getenv("OLLAMA_URL", "http://localhost:11434"),
    )
    ollama_model = st.text_input(
        "Modèle Ollama",
        value=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
    )
    render_assistant_view(
        df=df,
        questions=recommend_questions(df),
        history=st.session_state["agent_chat_history"],
        agent_factory=lambda: DataAnalysisAgent(
            ToolRegistry(df),
            OllamaClient(
                url=ollama_url,
                model=ollama_model,
            ),
        ),
        append_history=append_chat_history,
        on_history_change=lambda history: st.session_state.__setitem__(
            "agent_chat_history", history
        ),
    )


save_session(session_id, {
    "original_df": st.session_state["original_df"],
    "working_df": st.session_state["working_df"],
    "pending_df": st.session_state["pending_df"],
    "file_hash": st.session_state["file_hash"],
    "uploaded_filename": st.session_state["uploaded_filename"],
})
