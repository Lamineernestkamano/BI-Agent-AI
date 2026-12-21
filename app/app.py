
import hashlib
import os

import streamlit as st
import pandas as pd
import plotly.express as px

from session_storage import (
    get_or_create_session_id,
    save_session,
    load_session,
    clear_session,
    cleanup_expired_sessions
)


from analyzer import (
    load_dataset,
    analyze_dataframe,
    detect_outliers,
    detect_invalid_values,
    detect_useless_columns,
    detect_duplicates,
    calculate_quality_score,
    detect_numeric_text_columns,
    fill_missing_values,
    summarize_immediate_diagnostics
)

try:
    from .agent import DataAnalysisAgent
    from .agent_tools import ToolRegistry
    from .agent_ui import append_chat_history, format_tool_calls
    from .ollama_client import OllamaClient
except ImportError:
    from agent import DataAnalysisAgent
    from agent_tools import ToolRegistry
    from agent_ui import append_chat_history, format_tool_calls
    from ollama_client import OllamaClient


# Configuration de la page
st.set_page_config(
    page_title="BI Agent AI",
    page_icon="📊",
    layout="wide"
)


# Gestion de la session temporaire
session_id = get_or_create_session_id()
cleanup_expired_sessions()

# Initialisation des variables de session
st.session_state.setdefault("original_df", None)
st.session_state.setdefault("working_df", None)
st.session_state.setdefault("pending_df", None)
st.session_state.setdefault("file_hash", None)
st.session_state.setdefault("uploader_version", 0)
st.session_state.setdefault("uploaded_filename", None)
st.session_state.setdefault("agent_chat_history", [])

if "session_restored" not in st.session_state:
    saved_data = load_session(session_id)

    if saved_data is not None:
        st.session_state["original_df"] = saved_data.get("original_df")
        st.session_state["working_df"] = saved_data.get("working_df")
        st.session_state["pending_df"] = saved_data.get("pending_df")
        st.session_state["file_hash"] = saved_data.get("file_hash")
        st.session_state["uploaded_filename"] = saved_data.get(
            "uploaded_filename"
        )

    st.session_state["session_restored"] = True


# Interface principale
st.title("BI Agent AI")
st.subheader("Votre assistant intelligent d'analyse de données")
if st.button("Terminer la session"):
    clear_session(session_id)

    for key in [
        "original_df",
        "working_df",
        "pending_df",
        "file_hash",
        "uploaded_filename",
        "session_restored",
        "agent_chat_history",
    ]:
        st.session_state.pop(key, None)

    st.session_state["agent_chat_history"] = []
    st.session_state["uploader_version"] += 1

    if "sid" in st.query_params:
        del st.query_params["sid"]

    st.rerun()

st.write("Importez un fichier CSV ou Excel pour analyser vos données.")

uploaded_file = st.file_uploader(
    "Choisissez un fichier",
    type=["csv", "xlsx"],
    key=f"file_uploader_{st.session_state['uploader_version']}"
)


# Gestion du fichier importé ou restauré
if uploaded_file is not None:

    file_hash = hashlib.sha256(
        uploaded_file.getvalue()
    ).hexdigest()

    if st.session_state["file_hash"] != file_hash:
        st.session_state["original_df"] = None
        st.session_state["working_df"] = None
        st.session_state["pending_df"] = None
        st.session_state["file_hash"] = file_hash
        st.session_state["uploaded_filename"] = uploaded_file.name


if (
    uploaded_file is not None
    or st.session_state["working_df"] is not None
):

    try:

        # Charger les données uniquement si nécessaire
        if st.session_state["original_df"] is None:

            if uploaded_file is None:
                st.error("Impossible de retrouver le fichier original.")
                st.stop()

            loaded_df = load_dataset(uploaded_file)

            st.session_state["original_df"] = loaded_df.copy(deep=True)
            st.session_state["working_df"] = loaded_df.copy(deep=True)
            st.session_state["uploaded_filename"] = uploaded_file.name

        # Données actuellement utilisées
        df = st.session_state["working_df"]

        # Analyse générale
        report = analyze_dataframe(df)

        st.success("Fichier analysé avec succès.")

        # Diagnostics immédiats après l'import
        diagnostics = summarize_immediate_diagnostics(df)
        st.header("Diagnostics immédiats")

        diagnostic_columns = st.columns(3)
        diagnostic_columns[0].metric(
            "Doublons",
            diagnostics["duplicate_count"]
        )
        diagnostic_columns[1].metric(
            "Valeurs aberrantes",
            diagnostics["outlier_count"]
        )
        diagnostic_columns[2].metric(
            "Valeurs manquantes",
            diagnostics["missing_count"]
        )

        with st.expander("Voir les doublons"):
            if diagnostics["duplicate_rows"]:
                st.dataframe(
                    pd.DataFrame(diagnostics["duplicate_rows"]),
                    use_container_width=True
                )
            else:
                st.success("Aucun doublon détecté.")

        with st.expander("Voir les valeurs aberrantes"):
            if diagnostics["outlier_details"]:
                st.dataframe(
                    pd.DataFrame(diagnostics["outlier_details"]),
                    use_container_width=True
                )
            else:
                st.success("Aucune valeur aberrante détectée.")

        with st.expander("Voir les valeurs manquantes"):
            if diagnostics["missing_by_column"]:
                st.dataframe(
                    pd.DataFrame([
                        {"column": column, "missing_count": count}
                        for column, count in diagnostics["missing_by_column"].items()
                    ]),
                    use_container_width=True
                )
            else:
                st.success("Aucune valeur manquante détectée.")

        # Indicateurs clés
        st.header("Indicateurs clés")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Nombre de lignes",
            report["overview"]["total_rows"]
        )

        col2.metric(
            "Nombre de colonnes",
            report["overview"]["total_columns"]
        )

        col3.metric(
            "Doublons",
            report["overview"]["duplicate_rows"]
        )

        # Aperçu des données
        st.header("Aperçu des données")
        st.dataframe(df, use_container_width=True)

        # Qualité des données
        st.header("Qualité des données")

        missing_df = pd.DataFrame(report["missing_values"])

        st.dataframe(missing_df, use_container_width=True)

        # Détection des valeurs extrêmes
        st.header("Détection des valeurs extrêmes")

        outliers = detect_outliers(df)

        if outliers:
            outliers_df = pd.DataFrame(outliers)

            st.dataframe(
                outliers_df,
                use_container_width=True
            )

            total_outliers = sum(
                item["outlier_count"] for item in outliers
            )

            st.metric(
                "Total des valeurs extrêmes détectées",
                total_outliers
            )
        else:
            st.info("Aucune colonne numérique à analyser.")

        # Détection des valeurs incohérentes
        st.header("Détection des valeurs incohérentes")

        invalid_results = detect_invalid_values(df)

        invalid_df = pd.DataFrame(invalid_results)

        st.dataframe(invalid_df, use_container_width=True)

        total_invalid = sum(
            item["invalid_count"] for item in invalid_results
        )

        st.metric(
            "Total des valeurs négatives",
            total_invalid
        )

        # Détection des colonnes à examiner
        st.header("Détection des colonnes à examiner")

        useless_columns = detect_useless_columns(df)

        if useless_columns:
            useless_df = pd.DataFrame(useless_columns)

            st.warning(
                "Certaines colonnes nécessitent une vérification."
            )

            st.dataframe(
                useless_df,
                use_container_width=True
            )

            st.metric(
                "Colonnes à examiner",
                len(useless_columns)
            )
        else:
            st.success("Aucune colonne suspecte détectée.")

        # Détection avancée des doublons
        st.header("Détection avancée des doublons")

        duplicate_results = detect_duplicates(df)

        st.metric(
            "Lignes supplémentaires dupliquées",
            duplicate_results["duplicate_count"]
        )

        if not duplicate_results["duplicate_rows"].empty:
            st.warning("Des lignes dupliquées ont été détectées.")

            st.dataframe(
                duplicate_results["duplicate_rows"],
                use_container_width=True
            )
        else:
            st.success("Aucun doublon détecté.")

        # Score global de qualité
        st.header("Score global de qualité des données")

        quality = calculate_quality_score(df)

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Score global",
            f"{quality['overall_score']} %"
        )

        col2.metric(
            "Complétude",
            f"{quality['completeness_score']} %"
        )

        col3.metric(
            "Unicité",
            f"{quality['uniqueness_score']} %"
        )

        st.progress(quality["overall_score"] / 100)

        st.write(
            f"Cellules manquantes : {quality['missing_cells']}"
        )

        st.write(
            f"Lignes supplémentaires dupliquées : "
            f"{quality['duplicate_rows']}"
        )

        # Détection des nombres stockés en texte
        st.header("Détection des nombres stockés en texte")

        numeric_text_results = detect_numeric_text_columns(df)

        if numeric_text_results:
            numeric_text_df = pd.DataFrame(numeric_text_results)

            st.warning(
                "Certaines colonnes contiennent des valeurs "
                "numériques enregistrées comme du texte."
            )

            st.dataframe(
                numeric_text_df,
                use_container_width=True
            )

            st.metric(
                "Colonnes à vérifier",
                len(numeric_text_results)
            )
        else:
            st.success(
                "Aucune colonne numérique stockée en texte détectée."
            )

        # Préparation des données
        st.header("Préparation des données")

        # Restaurer les données originales
        if st.button("Restaurer les données originales"):

            st.session_state["working_df"] = (
                st.session_state["original_df"].copy(deep=True)
            )

            st.session_state["pending_df"] = None

            save_session(session_id, {
                "original_df": st.session_state["original_df"],
                "working_df": st.session_state["working_df"],
                "pending_df": None,
                "file_hash": st.session_state["file_hash"],
                "uploaded_filename": st.session_state["uploaded_filename"]
            })

            st.rerun()

        # Remplacement des valeurs manquantes
        st.subheader("Remplacement des valeurs manquantes")

        columns_with_missing = df.columns[
            df.isnull().any()
        ].tolist()

        if columns_with_missing:

            selected_missing_column = st.selectbox(
                "Choisissez une colonne",
                columns_with_missing
            )

            selected_strategy = st.selectbox(
                "Méthode de remplacement",
                ["Moyenne", "Médiane", "Mode", "Valeur personnalisée"]
            )

            strategy_mapping = {
                "Moyenne": "mean",
                "Médiane": "median",
                "Mode": "mode",
                "Valeur personnalisée": "value"
            }

            custom_value = None

            if selected_strategy == "Valeur personnalisée":
                custom_value = st.text_input(
                    "Saisissez la valeur de remplacement"
                )

            if st.button("Prévisualiser le remplacement"):

                try:
                    preview_df = fill_missing_values(
                        df,
                        selected_missing_column,
                        strategy_mapping[selected_strategy],
                        custom_value
                    )

                    st.session_state["pending_df"] = (
                        preview_df.copy(deep=True)
                    )

                    save_session(session_id, {
                        "original_df": st.session_state["original_df"],
                        "working_df": st.session_state["working_df"],
                        "pending_df": st.session_state["pending_df"],
                        "file_hash": st.session_state["file_hash"],
                        "uploaded_filename": st.session_state["uploaded_filename"]
                    })

                except Exception as error:
                    st.error(str(error))

            # Afficher la prévisualisation
            if st.session_state["pending_df"] is not None:

                st.success("Prévisualisation du remplacement")

                st.dataframe(
                    st.session_state["pending_df"],
                    use_container_width=True
                )

                col1, col2 = st.columns(2)

                with col1:
                    if st.button("Appliquer la transformation"):

                        st.session_state["working_df"] = (
                            st.session_state["pending_df"].copy(deep=True)
                        )

                        st.session_state["pending_df"] = None

                        save_session(session_id, {
                            "original_df": st.session_state["original_df"],
                            "working_df": st.session_state["working_df"],
                            "pending_df": None,
                            "file_hash": st.session_state["file_hash"],
                            "uploaded_filename": st.session_state["uploaded_filename"]
                        })

                        st.rerun()

                with col2:
                    if st.button("Annuler la transformation"):

                        st.session_state["pending_df"] = None

                        save_session(session_id, {
                            "original_df": st.session_state["original_df"],
                            "working_df": st.session_state["working_df"],
                            "pending_df": None,
                            "file_hash": st.session_state["file_hash"],
                            "uploaded_filename": st.session_state["uploaded_filename"]
                        })

                        st.rerun()

        else:
            st.success("Aucune valeur manquante à traiter.")

        # Visualisation des données
        st.header("Visualisation des données")

        numeric_columns = df.select_dtypes(
            include="number"
        ).columns.tolist()

        categorical_columns = df.select_dtypes(
            include=["object", "str", "category"]
        ).columns.tolist()

        if numeric_columns:

            selected_column = st.selectbox(
                "Choisissez une variable numérique",
                numeric_columns
            )

            fig = px.histogram(
                df,
                x=selected_column,
                title=f"Distribution de {selected_column}"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        if categorical_columns:

            selected_category = st.selectbox(
                "Choisissez une catégorie",
                categorical_columns
            )

            category_counts = (
                df[selected_category]
                .fillna("Non renseigné")
                .value_counts()
                .reset_index()
            )

            category_counts.columns = [
                selected_category,
                "Nombre"
            ]

            fig = px.bar(
                category_counts,
                x=selected_category,
                y="Nombre",
                title=f"Répartition par {selected_category}"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        # Statistiques numériques
        st.header("Statistiques numériques")
        st.json(report["numeric_statistics"])

        # Sauvegarde automatique de la session
        st.header("Agent IA local")
        ollama_url = st.text_input(
            "URL Ollama",
            value=os.getenv("OLLAMA_URL", "http://localhost:11434"),
            key="ollama_url",
        )
        ollama_model = st.text_input(
            "Modèle Ollama",
            value=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
            key="ollama_model",
        )

        for message in st.session_state["agent_chat_history"]:
            with st.chat_message(message["role"]):
                st.write(message["content"])

        question = st.chat_input("Posez une question sur les données importées")
        if question:
            st.session_state["agent_chat_history"] = append_chat_history(
                st.session_state["agent_chat_history"],
                {"role": "user", "content": question},
            )

            try:
                agent = DataAnalysisAgent(
                    ToolRegistry(df),
                    OllamaClient(url=ollama_url, model=ollama_model),
                )
                result = agent.answer(
                    question,
                    st.session_state["agent_chat_history"][:-1],
                )
            except Exception as error:
                result = None
                st.error(str(error))

            if result is not None:
                if result.error:
                    assistant_content = f"Erreur : {result.error}"
                else:
                    assistant_content = (
                        f"{result.answer}\n\n"
                        f"{format_tool_calls(result.tool_calls)}"
                    )
                st.session_state["agent_chat_history"] = append_chat_history(
                    st.session_state["agent_chat_history"],
                    {"role": "assistant", "content": assistant_content},
                )
                st.rerun()

        save_session(session_id, {
            "original_df": st.session_state["original_df"],
            "working_df": st.session_state["working_df"],
            "pending_df": st.session_state["pending_df"],
            "file_hash": st.session_state["file_hash"],
            "uploaded_filename": st.session_state["uploaded_filename"]
        })

    except Exception as error:
        st.error(f"Erreur pendant l'analyse : {error}")

else:
    st.info("Veuillez importer un fichier CSV ou Excel pour commencer.")
