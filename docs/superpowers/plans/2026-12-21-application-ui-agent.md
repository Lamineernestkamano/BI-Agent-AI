# Application UI and Agent Experience Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Refondre l’application Streamlit en expérience navigable avec diagnostics immédiats, visualisations recommandées et assistant avec questions suggérées.

**Architecture:** Une couche shell/pages conservera Streamlit comme plateforme. Des modules déterministes recommanderont les diagrammes/questions; les vues afficheront ces résultats et délégueront les faits critiques aux outils locaux existants.

**Tech Stack:** Python, Streamlit, pandas, Plotly, Ollama.

**Spec:** `docs/superpowers/specs/2026-12-21-application-ui-agent-design.md`

## Global Constraints

- Streamlit/pandas/Plotly/Ollama restent utilisés.
- Aucun outil ne reçoit du code pandas arbitraire.
- Les sorties assistant restent bornées.
- Changer de fichier réinitialise les recommandations et l’historique du fichier précédent.
- Les chiffres critiques proviennent des outils locaux.
- Recommander au maximum 3 visualisations et 3 à 5 questions.

## Review Focus

- Aucun fichier numérique/catégoriel : aucun diagramme vide et un état explicatif.
- Données catégorielles à forte cardinalité : Top N ou avertissement, pas un graphique illisible.
- Question suggérée liée à une colonne absente : elle doit être filtrée.
- Changement de fichier : ancien historique/recommandations non conservés.
- Ollama indisponible : page Assistant claire et application utilisable.

---

### Task 1: Recommander des diagrammes adaptés

**Files:**
- Create: `app/chart_recommender.py`
- Test: `tests/test_chart_recommender.py`

**Interfaces:**
- Produces: `recommend_charts(df: pd.DataFrame, limit: int = 3) -> list[dict]`.
- Dict keys: `chart_type`, `columns`, `reason`.

- [ ] Write test for one numeric column expecting `histogram`.
- [ ] Write test for low-cardinality category expecting `bar` (at most 20 uniques and at most 50% of non-null rows).
- [ ] Write test for high-cardinality category expecting `bar_top10` or an explicit high-cardinality warning.
- [ ] Write test for no chartable columns returning `[]`.
- [ ] Run `python -m unittest tests/test_chart_recommender.py -v`.
Expected: FAIL because `app.chart_recommender` is absent.
- [ ] Implement `recommend_charts` in `app/chart_recommender.py`.
- [ ] Run test and the project suite.
Expected: PASS.
- [ ] Commit with `feat: recommend adapted charts`.

### Task 2: Recommander des questions pertinentes

**Files:**
- Create: `app/question_recommender.py`
- Test: `tests/test_question_recommender.py`

**Interfaces:**
- Produces: `recommend_questions(df: pd.DataFrame, limit: int = 5) -> list[str]`.

- [ ] Write tests for missing/duplicate/numeric/category questions.
- [ ] Write test limiting and excluding absent-column references.
- [ ] Run test.
Expected: FAIL because module is absent.
- [ ] Implement `recommend_questions`.
- [ ] Run test and project suite.
Expected: PASS.
- [ ] Commit with `feat: suggest relevant data questions`.

### Task 3: Coque applicative et navigation

**Files:**
- Create: `app/ui_shell.py`
- Modify: `app/app.py`
- Test: `tests/test_ui_shell.py`

**Interfaces:**
- Produces: `render_sidebar(current_view) -> str`, `render_app_header(title, subtitle)`.

- [ ] Write test for navigation labels and active view.
- [ ] Run test.
Expected: FAIL because shell module/UI is absent.
- [ ] Implement shell helpers and reduce `app.py` to configuration/routing/session.
- [ ] Run test and project suite.
Expected: PASS.
- [ ] Commit with `feat: add application navigation`.

### Task 4: Vues Vue d’ensemble et Qualité

**Files:**
- Create: `app/views.py`
- Modify: `app/app.py`
- Test: `tests/test_views.py`

**Interfaces:**
- Produces: `render_overview_view(df)`, `render_quality_view(df)`.

- [ ] Write tests for KPI keys and quality section rendering helpers.
- [ ] Run test.
Expected: FAIL because view helpers are absent.
- [ ] Implement overview/quality views and immediate diagnostics.
- [ ] Run test and project suite.
Expected: PASS.
- [ ] Commit with `feat: add overview and quality views`.

### Task 5: Vue Visualisations

**Files:**
- Modify: `app/views.py`
- Test: `tests/test_views.py`

- [ ] Write test for chart recommendation rendering and manual override.
- [ ] Run test.
Expected: FAIL.
- [ ] Implement recommendation cards and Plotly renderer.
- [ ] Run test and project suite.
Expected: PASS.
- [ ] Commit with `feat: show adapted visualizations`.

### Task 6: Assistant permanent et questions proposées

**Files:**
- Modify: `app/views.py`
- Modify: `app/app.py`
- Test: `tests/test_assistant_view.py`

- [ ] Write test for suggested-question to chat flow and file-change reset.
- [ ] Run test.
Expected: FAIL.
- [ ] Implement assistant page with suggested buttons, chat input, history and Ollama errors.
- [ ] Run test and project suite.
Expected: PASS.
- [ ] Commit with `feat: add suggested questions and assistant`.

### Task 7: Documentation et validation

**Files:**
- Modify: `README.md`
- Modify: `requirements.txt` if needed

- [ ] Update run/navigation/Ollama documentation.
- [ ] Run full suite.
Expected: 27+ tests PASS.
- [ ] Run Streamlit smoke server and verify HTTP 200.
- [ ] Commit with `docs: document application UI`.
