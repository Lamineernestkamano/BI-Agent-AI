import streamlit as st


VIEWS = [
    "Import",
    "Vue d’ensemble",
    "Qualité",
    "Visualisations",
    "Experts",
    "Assistant",
]


def render_sidebar():
    st.sidebar.title("BI Agent AI")
    st.sidebar.caption("Assistant d’analyse locale")
    return st.sidebar.radio("Navigation", VIEWS, label_visibility="collapsed")


def render_app_header(title, subtitle):
    st.markdown(
        f'<div class="app-header"><h1>{title}</h1>'
        f'<div style="color:#667085">{subtitle}</div></div>',
        unsafe_allow_html=True,
    )
