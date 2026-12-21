# BI-Agent-AI Local Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ajouter les diagnostics immédiats et un agent IA local Ollama vérifiable au périmètre analytique approuvé.

**Architecture:** Une couche d’outils Python déterministes sera enregistrée dans un agent minimal. Ollama recevra les questions et un contexte borné, devra demander des outils avec une sortie JSON validée, puis expliquera les résultats locaux sans accès direct au DataFrame ni exécution de code.

**Tech Stack:** Python, Streamlit, pandas, Plotly, Ollama, `requests` (ou stdlib), unittest/pytest disponible dans l’environnement.

**Spec:** `docs/superpowers/specs/2026-12-21-bi-agent-ai-local-agent-design.md`

## Global Constraints

- Ollama URL par défaut `http://localhost:11434` et modèle par défaut `qwen2.5:7b`, tous deux configurables.
- Aucun outil ne doit exécuter du code arbitraire ou accepter une expression pandas.
- Les chiffres critiques proviennent des outils locaux, pas de génération libre.
- La mémoire est éphémère dans la session Streamlit.
- Aucun secret/API externe ni persistance des données n’est ajouté.

## Review Focus

- Ollama arrêté : l’application reste utilisable et affiche une erreur claire. Test : `test_ollama_unavailable_is_not_success`.
- Sortie agent hors format : elle est rejetée sans exécution. Test : `test_reject_unknown_or_malformed_tool_request`.
- Grand DataFrame : les sorties outil restent bornées. Test : `test_preview_is_bounded`.
- Dataset sans colonnes numériques : les aberrations retournent une liste vide, pas une exception. Test : `test_non_numeric_outliers`.
- Paramètre d’outil invalide : aucune lecture ou exception brute. Test : `test_tool_rejects_unknown_column`.

---

### Task 1: Diagnostics immédiats après import

**Files:**
- Modify: `app/app.py`
- Test: `tests/test_immediate_diagnostics.py`

**Interfaces:**
- Consumes: `working_df`, `detect_duplicates`, `detect_outliers`, analyse des manquants.
- Produces: un bloc Streamlit avec compteurs doublons/manquants/aberrants et aperçus.

- [ ] **Step 1: Write failing tests for missing/duplicate/outlier counts**

Créer `tests/test_immediate_diagnostics.py` avec un DataFrame contenant une ligne dupliquée, une valeur manquante et une valeur aberrante IQR, puis vérifier les compteurs attendus via les fonctions existantes ou un nouvel helper de présentation.

- [ ] **Step 2: Run test and verify it fails**

Run: `python -m unittest tests/test_immediate_diagnostics.py -v`
Expected: FAIL because the immediate diagnostics helper/block is absent.

- [ ] **Step 3: Implement diagnostic summary helper and immediate UI block**

Ajouter dans `app/app.py` ou un module spécialisé une fonction retournant les trois compteurs et chemins d’aperçu, puis afficher cette section dès que `working_df` est chargé, avant les sections détaillées existantes.

- [ ] **Step 4: Run tests**

Run: `python -m unittest discover -s tests -p 'test*.py' -v`
Expected: PASS, including the new diagnostics tests.

- [ ] **Step 5: Commit**

```bash
git add app/app.py tests/test_immediate_diagnostics.py
git commit -m "feat: show immediate data diagnostics"
```

### Task 2: Outils locaux vérifiables

**Files:**
- Create: `app/agent_tools.py`
- Test: `tests/test_agent_tools.py`

**Interfaces:**
- Produces: `ToolRegistry.execute(name, arguments) -> dict`.
- Tool names: `dataset_summary`, `column_types`, `missing_values`, `duplicates`, `outliers`, `numeric_statistics`, `preview`.

- [ ] **Step 1: Write failing tool registry tests**

Tester les noms autorisés, inconnus, colonne inconnue, bornage de prévisualisation, dataset sans numérique et sérialisabilité JSON.

- [ ] **Step 2: Run test and verify it fails**

Run: `python -m unittest tests/test_agent_tools.py -v`
Expected: FAIL because `app.agent_tools` is absent.

- [ ] **Step 3: Implement `ToolRegistry` and tool functions**

Créer `app/agent_tools.py` avec registre strict, validation des arguments et sorties JSON. Réutiliser les fonctions de `app/analyzer.py` sans expressions pandas arbitraires.

- [ ] **Step 4: Run tests**

Run: `python -m unittest tests/test_agent_tools.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/agent_tools.py tests/test_agent_tools.py
git commit -m "feat: add safe local agent tools"
```

### Task 3: Client Ollama local

**Files:**
- Create: `app/ollama_client.py`
- Test: `tests/test_ollama_client.py`

**Interfaces:**
- Produces: `OllamaClient(url, model, timeout_seconds=30).chat(messages) -> str`.
- Configuration: environment variables `OLLAMA_URL` and `OLLAMA_MODEL`.

- [ ] **Step 1: Write failing client tests**

Tester configuration par défaut, URL invalide/non-Ollama, indisponibilité réseau et réponse Ollama valide.

- [ ] **Step 2: Run test and verify it fails**

Run: `python -m unittest tests/test_ollama_client.py -v`
Expected: FAIL because `app.ollama_client` is absent.

- [ ] **Step 3: Implement Ollama client**

Créer `app/ollama_client.py`, utiliser l’API `/api/chat`, gérer les délais et transformer les erreurs techniques en exceptions utilisateur explicites.

- [ ] **Step 4: Run tests**

Run: `python -m unittest tests/test_ollama_client.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/ollama_client.py tests/test_ollama_client.py
git commit -m "feat: add local Ollama client"
```

### Task 4: Boucle agent minimale

**Files:**
- Create: `app/agent.py`
- Test: `tests/test_agent.py`

**Interfaces:**
- Produces: `DataAnalysisAgent(registry, ollama_client).answer(question, history) -> AgentResult`.
- `AgentResult` contains `answer`, `tool_calls`, `error`.

- [ ] **Step 1: Write failing agent tests**

Tester outil inconnu refusé, JSON malformé refusé, appel autorisé exécuté, réponse finale et indisponibilité Ollama.

- [ ] **Step 2: Run test and verify it fails**

Run: `python -m unittest tests/test_agent.py -v`
Expected: FAIL because `app.agent` is absent.

- [ ] **Step 3: Implement bounded agent loop**

Créer `app/agent.py` avec prompt système, validation JSON, maximum d’un ou deux tours outil, mémoire courte fournie par appel et aucun accès autre que `ToolRegistry`.

- [ ] **Step 4: Run tests**

Run: `python -m unittest tests/test_agent.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/agent.py tests/test_agent.py
git commit -m "feat: add bounded local data agent"
```

### Task 5: Interface chat Streamlit

**Files:**
- Modify: `app/app.py`
- Test: `tests/test_agent_ui.py`

- [ ] **Step 1: Add failing UI-state tests if Streamlit test tooling exists**

Sinon, tester les fonctions pures de construction d’historique et de contexte dans `tests/test_agent_ui.py`.

- [ ] **Step 2: Run test and verify it fails**

Run: `python -m unittest tests/test_agent_ui.py -v`
Expected: FAIL because agent UI state helpers are absent.

- [ ] **Step 3: Integrate chat panel**

Ajouter configuration Ollama, historique de session, champ de question, appel à `DataAnalysisAgent`, affichage des outils utilisés et erreurs utilisateur.

- [ ] **Step 4: Run tests**

Run: `python -m unittest discover -s tests -p 'test*.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/app.py tests/test_agent_ui.py
git commit -m "feat: integrate local agent chat"
```

### Task 6: Dépendances, documentation et validation finale

**Files:**
- Modify: `requirements.txt`
- Modify: `README.md`
- Modify: `tests/...` if needed

- [ ] **Step 1: Add Ollama HTTP dependency**

Déclarer la dépendance choisie dans `requirements.txt` sans ajouter de fournisseur externe.

- [ ] **Step 2: Document Ollama setup and run**

Documenter installation Ollama, modèle `qwen2.5:7b`, variables `OLLAMA_URL`/`OLLAMA_MODEL`, lancement Streamlit et comportement hors ligne.

- [ ] **Step 3: Run full test suite**

Run: `python -m unittest discover -s tests -p 'test*.py' -v`
Expected: PASS.

- [ ] **Step 4: Run application smoke check**

Run: `python -m streamlit run app/app.py`
Expected: application starts and import diagnostics/agent panel render.

- [ ] **Step 5: Commit**

```bash
git add requirements.txt README.md
git commit -m "docs: document local agent setup"
```
