# Specialist Experts Agent Team Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ajouter une équipe de six experts locaux accessibles dans l’application, avec routage, outils autorisés et entraînement supervisé de base.

**Architecture:** Des modules experts spécialisés seront enregistrés dans un registre. Un routeur déterministe/Ollama choisira ou validera un expert. Les calculs critiques utiliseront pandas/scikit-learn; Ollama expliquera les sorties.

**Tech Stack:** Python, Streamlit, pandas, scikit-learn, Ollama.

**Spec:** `docs/superpowers/specs/2026-12-21-specialist-experts-agent-team-design.md`

## Global Constraints

- Six experts disponibles : Analyst, Data Scientist, Machine Learning, Qualité, BI, Statistique.
- Aucun code arbitraire ou expression pandas injectée.
- Ollama est local et ses choix hors registre sont rejetés.
- Classification/régression supervisées de base uniquement.
- Aucune modification automatique des données.
- Tout entraînement doit être confirmé explicitement.
- Classification : au moins 100 lignes, 20 observations par classe et test split 20 % par défaut.
- Ollama ne reçoit pas les lignes brutes ; modèles entraînés uniquement en mémoire de session.

## Review Focus

- Target manquante/inconnue : refus clair.
- Dataset trop petit ou classe rare : refus clair.
- Target/feature fuite évidente : avertissement.
- Modèle hors allowed list : refus.
- Ollama indisponible : sélection manuelle.
- Sortie Ollama hors format : fallback sans exécution.
- Dataset sous seuils : refus ML explicite.

---

### Task 1: Registre et routeur experts

**Files:**
- Create: `app/expert_registry.py`
- Create: `app/expert_router.py`
- Test: `tests/test_expert_registry.py`

- [ ] Write failing tests for six experts, unknown expert and allowed routing.
- [ ] Run tests.
Expected: FAIL because modules are absent.
- [ ] Implement registry and validated router.
- [ ] Run tests and project suite.
Expected: PASS.
- [ ] Commit.

### Task 2: Outils expertises locales

**Files:**
- Create: `app/expert_tools.py`
- Test: `tests/test_expert_tools.py`

- [ ] Write failing tests for quality/data analyst/BI/stat tools.
- [ ] Run tests.
Expected: FAIL.
- [ ] Implement bounded expert tools.
- [ ] Run tests and suite.
Expected: PASS.
- [ ] Commit.

### Task 3: Workflow ML supervisé de base

**Files:**
- Create: `app/ml_tools.py`
- Test: `tests/test_ml_tools.py`
- Modify: `requirements.txt`

- [ ] Write failing tests for classification, regression, invalid target and rare class.
- [ ] Run tests.
Expected: FAIL.
- [ ] Implement validation/split/preprocessing/train/metrics.
- [ ] Run tests and suite.
Expected: PASS.
- [ ] Commit.

### Task 4: Page Experts

**Files:**
- Modify: `app/ui_shell.py`
- Modify: `app/app.py`
- Create: `app/views.py` expert section
- Test: `tests/test_expert_view.py`

- [ ] Write failing tests/helpers for expert selection and route fallback.
- [ ] Run tests.
Expected: FAIL.
- [ ] Integrate Experts navigation and expert cards.
- [ ] Run tests and suite.
Expected: PASS.
- [ ] Commit.

### Task 5: Assistant expertisé et entraînement UI

**Files:**
- Modify: `app/views.py`
- Modify: `app/app.py`

- [ ] Write failing tests for explicit ML form and result rendering.
- [ ] Run tests.
Expected: FAIL.
- [ ] Integrate expert chat/tool calls and ML confirmation.
- [ ] Run tests and suite.
Expected: PASS.
- [ ] Commit.

### Task 6: Documentation et validation

- [ ] Update README dependencies/navigation.
- [ ] Run full suite.
- [ ] Start Streamlit and verify HTTP 200.
- [ ] Commit.
