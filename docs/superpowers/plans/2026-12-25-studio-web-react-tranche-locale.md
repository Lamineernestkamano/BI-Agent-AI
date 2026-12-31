# Studio web React — tranche locale Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Livrer la tranche verticale locale import CSV/XLSX → vue d’ensemble → qualité → assistant structuré, dans une SPA React/TypeScript professionnelle « Console sombre » branchée sur l’API FastAPI et `biai_core`.

**Architecture:** `biai_core` reçoit le durcissement confidentialité des prompts, `assistant_presentation` et `DatasetLibrary` sur `ArtifactStore`. `biai_api` ajoute routes datasets/assistant, erreurs normalisées et service du build SPA. `apps/web` est une SPA React 19/Vite/TypeScript avec design system CSS maison. Streamlit reste le client transitoire pour Visualisations, Experts et ML.

**Tech Stack:** Python ≥ 3.10 (`.venv`), FastAPI, Pydantic v2, pandas, `unittest` + `TestClient` ; React 19, TypeScript strict, Vite 6, React Router 7, Vitest 3 + Testing Library + jsdom.

**Spec:** `docs/superpowers/specs/2026-12-25-studio-web-react-tranche-locale-design.md`

## Global Constraints

- Les 146 tests existants restent **inchangés et verts** ; nouveaux tests Python dans de nouveaux fichiers `tests/test_*.py`.
- Tête Alembic `0001_baseline` inchangée ; aucune migration ni modification de schéma SQLite.
- `packages/biai_core` n’importe jamais `fastapi`, `starlette`, `uvicorn`, `streamlit`, `plotly`, `app`, `biai_api`.
- Shims `app/*` préservés ; aucune fonctionnalité ajoutée à Streamlit.
- Stockage : `LocalArtifactStore` existant, racine `<BIAI_DATA_DIR>/artifacts`, workspace `"local"`.
- Confidentialité absolue : jamais de lignes brutes, d’échantillons de lignes dupliquées/aberrantes ni d’indices de lignes dans les prompts LLM ; seuls agrégats bornés, statistiques, modalités et clés d’agrégation sont transmis.

- Bornes : fichier ≤ 200 Mo (`MAX_FILE_SIZE`), question ≤ 2 000 caractères, tableaux/barres présentés ≤ 20 éléments, historique borné par le cœur.
- API : `/api/v1/health` strictement inchangé ; enveloppe `{"data": ...}` / `{"error": {"code", "message", "details?"}}` ; upload sans multipart (`POST /api/v1/datasets?filename=...`, corps binaire brut).
- SPA : thème sombre uniquement, aucune police/CDN distant, pas de bibliothèque UI lourde ; `node_modules`/`dist` ignorés, `package-lock.json` commité.
- Accessibilité WCAG 2.2 AA (focus visible, clavier, libellés, `aria-live`, `role="alert"`, `prefers-reduced-motion`).
- TDD : test rouge → implémentation minimale → vert → commit par tâche ; commandes PowerShell depuis `C:\BI-Agent-AI`.

## Review Focus

1. **Noms de fichiers d’import** : un CSV nommé `logements 2026 (été).csv` doit être accepté avec son nom affiché tel quel ; `../evil.csv`, `a\b.csv` ou `notes.txt` doivent être refusés proprement. Test dans Task 4.
2. **Valeurs spéciales pandas** : cellules vides, `NaN`, nombres extrêmes ou négatifs doivent produire du JSON valide (`null`, pas `NaN`) sans erreur 500. Tests dans Tasks 3, 4 et 5.
3. **Upload sans `Content-Length`** (corps chunked) et dépassement de 200 Mo : lecture bornée, `413 file_too_large` avant parsing/persistance. Tests dans Task 4.
4. **Données volumineuses/larges** : aperçus doublons, échantillons aberrants, barres et tableaux restent bornés (≤ 20) avec drapeaux `truncated` cohérents. Tests dans Tasks 2, 3, 4 et 10.
5. **Ollama introuvable ou détaillé** : modèle absent → repli local avec notice nommant le modèle (jamais 502) ; erreur interne contenant un chemin ou un détail → message générique sans fuite. Tests dans Tasks 1, 4 et 5.

## File Structure

- Cœur : `packages/biai_core/biai_core/ai/agent.py` (durcissement prompts, champs `AgentResult`, modèle introuvable), `ai/assistant_presentation.py` (nouveau), `datasets/library.py` (nouveau).
- API : `apps/api/biai_api/main.py`, `errors.py`, `schemas.py`, `deps.py`, `static.py`, `routes/datasets.py`, `routes/assistant.py`.
- Frontend : `apps/web/` (config Vite/TS/Vitest), `src/styles/`, `src/lib/` (`types.ts`, `api.ts`, `format.ts`), `src/app/` (`App.tsx`, `WorkspaceProvider.tsx`, `AppShell.tsx`), `src/components/`, `src/features/{import,overview,quality,assistant}/`.
- Tests : nouveaux `tests/test_agent_privacy.py`, `tests/test_assistant_presentation.py`, `tests/test_dataset_library.py`, `tests/test_api_datasets.py`, `tests/test_api_assistant.py`, `tests/test_api_static.py` ; frontend `src/**/*.test.tsx?`.

---

### Task 1: Confidentialité des prompts, modes d’agent et modèle Ollama introuvable

**Files:**
- Modify: `packages/biai_core/biai_core/ai/agent.py`
- Modify: `packages/biai_core/biai_core/ai/expert_assistant.py`
- Test: `tests/test_agent_privacy.py`

**Interfaces:**
- Consumes: `ToolRegistry`, `ExpertAssistant`, `DataAnalysisAgent`, `format_explanation_payload`, `format_outlier_summary`, `OllamaModelNotFoundError`.
- Produces: `AgentResult.mode: str = ""`, `AgentResult.notice: str = ""`, `AgentResult.tool_result: dict | None = None` ; `format_outlier_summary(tool_result, max_chars=MAX_EXPLANATION_CHARS, include_samples=False)` ; `model_not_found_reason(ollama_client) -> str` (nom plus tard utilisé par l’API).

- [ ] **Step 1: Write failing tests** in `tests/test_agent_privacy.py` (numpy/pandas data, fakes locaux). Couvrir exactement :

```python
def test_outlier_summary_hides_samples_by_default():
    agent_shape = {"outliers": [{"column": "v", "outlier_count": 1, "lower_limit": 0, "upper_limit": 10, "outlier_values": [1234.5]}]}
    expert_shape = {"columns": {"v": {"outlier_count": 1, "lower_bound": 0, "upper_bound": 10, "row_indices": ["ROWIDX_SECRET"]}}}
    assert "1234.5" not in format_outlier_summary(agent_shape)
    assert "outlier_count=1" in format_outlier_summary(agent_shape)
    assert "1234.5" in format_outlier_summary(agent_shape, include_samples=True)
    assert "ROWIDX_SECRET" not in format_outlier_summary(expert_shape)

def test_preview_prompt_omits_rows_but_keeps_columns_and_count():
    # df: {"name": ["ALPHA", "SENTINEL_ROW_VALUE"]}, fake responses:
    # ['{"tool":"preview","arguments":{"limit":5}}', "ok"]
    # prompt = ollama.calls[1][-1]["content"]
    # assert "SENTINEL_ROW_VALUE" not in prompt
    # assert '"columns"' in prompt and "name" in prompt and '"row_count": 2' in prompt
```

- [ ] **Step 2: Add remaining tests** dans le même fichier :
  - `test_duplicates_prompt_omits_rows_but_keeps_count` : 3 lignes identiques `"DUPLICATE_SENTINEL"`, outil `duplicates` → prompt sans `DUPLICATE_SENTINEL`, contient `"duplicate_count": 2`.
  - `test_filter_prompt_omits_row_indices` : `ExpertAssistant(df, "data_analyst", fake)` avec index `["IDX_SECRET_1","IDX_SECRET_2","IDX_SECRET_3"]` et fake `['{"tool":"filter","arguments":{"column":"region","operator":"eq","value":"north"}}', "ok"]` → prompt `ollama.calls[1][-1]["content"]` sans `IDX_SECRET`, contient `"row_count": 2`.
  - `test_expert_outliers_prompt_omits_row_indices` : `ExpertAssistant(df, "data_quality", fake)` avec outlier et index `OUTLIER_INDEX_SECRET` → prompt sans `OUTLIER_INDEX_SECRET`, contient `outlier_count=1` et le nom de colonne.
  - `test_model_not_found_uses_local_fallback_with_model_notice` : fake avec attribut `model="qwen-missing:7b"` levant `OllamaModelNotFoundError`; question `"Quel est le résumé général ?"` → `error == ""`, `mode == "local"`, `notice` contient `qwen-missing:7b` et `introuvable`, `tool_calls == [{"tool":"dataset_summary","arguments":{}}]`, `tool_result["total_rows"] == 3`, `answer` contient `total_rows`.
  - `test_model_not_found_on_explanation_uses_local_template_with_tool_result` : réponses `['{"tool":"dataset_summary","arguments":{}}', OllamaModelNotFoundError("x")]` → même mode/notice, `tool_result["total_rows"] == 3`, `answer` contient `total_rows`.
  - `test_model_not_found_without_model_attribute_uses_generic_notice` : fake sans `.model` → `notice` contient `modèle` et `introuvable`.
  - `test_direct_answer_model_not_found_uses_local_fallback` : `['{"tool":null,"arguments":{}}', OllamaModelNotFoundError("x")]`, question sans outil planifiable → `mode == "local"`, `tool_calls == []`, `tool_result is None`, `answer` contient `Aucune explication IA`.
  - `test_success_marks_ollama_mode_and_tool_result` : réponses `['{"tool":"dataset_summary","arguments":{}}', "Explication."]` → `mode == "ollama"`, `notice == ""`, `tool_result["total_rows"] == 3`, `answer == "Explication."`.
  - `test_local_fallback_marks_mode_notice_and_tool_result` : `OllamaUnavailableError` sur question résumé → `mode == "local"`, `notice == UNAVAILABLE_REASON`, `tool_result["total_rows"] == 3`, `answer` contient `total_rows` ; variante question sans outil → `tool_result is None`.

- [ ] **Step 3: Run tests, verify RED** : `.\.venv\Scripts\python.exe -m unittest tests.test_agent_privacy -v` (ou `discover -s tests -p "test_agent_privacy.py"`). Expected: échecs (`TypeError`/assertions `mode`/`include_samples`).

- [ ] **Step 4: Implement privacy hardening in `agent.py`**
  - `from .ollama_client import OllamaModelNotFoundError`.
  - `format_outlier_summary(tool_result, max_chars=MAX_EXPLANATION_CHARS, include_samples=False)` : quand `include_samples=False`, ne rendre qu’avec `sample_limit=0` (compteurs + bornes) ; le chemin `include_samples=True` garde le comportement actuel (échantillons).
  - `format_explanation_payload` : avant sérialisation JSON, appliquer `_sanitize_tool_result(tool_name, tool_result)` :
    - `preview` : remplacer par `{"columns": [clés ordonnées des lignes], "row_count": len(rows)}` ;
    - `duplicates` / `duplicate_summary` : copier le dict sans `rows`, `duplicate_rows`, `sample` ;
    - `filter` / `filter_rows` : copier sans `row_indices`, `indices`, `rows` (garder `row_count`) ;
    - `outliers` : déjà routé vers `format_outlier_summary(tool_result)` sans échantillons ;
    - autres outils : résultat inchangé. Conserver la troncature `MAX_EXPLANATION_CHARS`.
  - `expert_assistant.py` : `_local_template` appelle `format_outlier_summary(tool_result, include_samples=True)` (affichage local inchangé).

- [ ] **Step 5: Implement `AgentResult` enrichi et modes dans `agent.py`**
  - Champs additifs : `mode: str = ""`, `notice: str = ""`, `tool_result: dict | None = None`.
  - `def model_not_found_reason(ollama_client) -> str` : `f"Le modèle Ollama « {model} » est introuvable : analyse locale de secours."` si `getattr(client, "model", None)` non vide, sinon `"Le modèle Ollama configuré est introuvable : analyse locale de secours."`.
  - Dans `answer`, `_direct_answer` et les appels d’explication : intercepter `OllamaModelNotFoundError` partout où `OllamaTimeoutError`/`OllamaUnavailableError` le sont, avec `model_not_found_reason(self.ollama_client)`.
  - Tous les retours de succès Ollama : `mode="ollama"` ; les retours outil incluent `tool_result=tool_result` (y compris les replis locaux avec outil).
  - `_local_answer(question, reason)` : chaque retour porte `mode="local"`, `notice=reason`, `tool_result=tool_result` si l’outil a été exécuté ; `_local_template` appelle `format_outlier_summary(tool_result, include_samples=True)` pour conserver l’affichage Streamlit actuel.
  - Les retours `AgentResult(error=...)` gardent `mode=""`, `notice=""`, `tool_result=None`.

- [ ] **Step 6: Verify GREEN + non-régression**
  - `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_agent_privacy.py" -v` → tous PASS.
  - `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"` → 146 existants + nouveaux PASS, sortie propre.
  - Vérifier que `format_explanation_payload` garde `"row_count": 4` pour `dataset_profile` (test expert existant).

- [ ] **Step 7: Commit**
```powershell
git add packages/biai_core/biai_core/ai/agent.py packages/biai_core/biai_core/ai/expert_assistant.py tests/test_agent_privacy.py
git commit -m "fix: harden LLM prompt payloads and expose agent fallback modes"
```

---

### Task 2: Présentation structurée de l’assistant

**Files:**
- Create: `packages/biai_core/biai_core/ai/assistant_presentation.py`
- Test: `tests/test_assistant_presentation.py`

**Interfaces:**
- Consumes: `AgentResult` (Task 1), `UNAVAILABLE_REASON`, `json_safe`.
- Produces: `MAX_TABLE_ROWS = 20`, `MAX_BARS = 20`, `TOOL_LABELS: dict[str,str]`, `present_assistant_result(result: AgentResult) -> dict`.

`present_assistant_result` retourne exactement `{"mode": "ollama"|"local", "notice": str, "answer": str, "blocks": list[dict], "tools": list[dict]}`. Lève `ValueError` si `result.error` non vide. `tools` : `[{"name": call["tool"], "label": TOOL_LABELS.get(name, name), "arguments": call.get("arguments", {})}]` depuis `result.tool_calls`. `mode` vaut `"ollama"` si `result.mode == "ollama"` sinon `"local"`; en local `notice = result.notice or UNAVAILABLE_REASON`. En local, `answer` est **toujours** reconstruit depuis `result.tool_result` : `result.answer` (JSON brut) n’est jamais réutilisé. En mode ollama, `answer = result.answer.strip()`. `blocks` : construites uniquement depuis `result.tool_result` ; `[]` si absent ou outil non mappé.

**Libellés `TOOL_LABELS`** : `dataset_summary`: `Résumé du jeu de données`, `column_types`: `Types des colonnes`, `missing_values`: `Valeurs manquantes`, `duplicates`: `Lignes dupliquées`, `outliers`: `Valeurs aberrantes`, `numeric_statistics`: `Statistiques numériques`, `categorical_summary`: `Répartition des catégories`, `preview`: `Aperçu des données`.

**Règles par outil (tri + bornes + textes exacts) :**
- `missing_values` : trier `missing_by_column` par `missing_count` décroissant ; synthèse `"Les colonnes les plus incomplètes sont " + ", ".join(f"{column} ({count})" pour les 5 premiers) + "."` ou `"Aucune valeur manquante n’a été détectée."` si vide ; bloc `bars` titre `Valeurs manquantes par colonne`, items `{label, value: count, display: str(count), share: round(count / max_count, 4)}` (≤ 20, `share` dans [0,1]) ; vide → `blocks=[]`.
- `dataset_summary` : `metrics` titre `Résumé du jeu de données`, items `Lignes`, `Colonnes`, `Lignes dupliquées` (valeurs chaînes via `_format_metric`) ; synthèse `f"Le jeu de données compte {total_rows} lignes, {total_columns} colonnes et {duplicate_rows} ligne(s) dupliquée(s)."`.
- `column_types` : `table` titre `Types des colonnes`, colonnes `[{key:"name",label:"Colonne"},{key:"type",label:"Type"}]` ; synthèse `f"{len(columns)} colonne(s) décrite(s)."`.
- `duplicates` : `metrics` titre `Lignes dupliquées` item `Doublons détectés` = `duplicate_count` ; si `rows` non vide, `table` titre `Aperçu des lignes dupliquées` (colonnes = union ordonnée des clés, labels = clés, lignes ≤ 20, `caption` `"Aperçu limité aux 20 premières lignes."` si tronqué) ; synthèse `"Aucune ligne dupliquée n’a été détectée."` ou `f"{n} ligne(s) dupliquée(s) détectée(s)."`.
- `outliers` : source `outliers` (liste) ou `columns` (dict) ; `table` titre `Valeurs aberrantes`, colonnes `Colonne`, `Valeurs aberrantes` (`outlier_count`), `Borne inférieure`, `Borne supérieure`, `Échantillon` (3 premières valeurs de `outlier_values`/`row_indices` jointes par `", "` ou `—`), lignes ≤ 20 ; synthèse `"Aucune valeur aberrante détectée."` ou `"Valeurs aberrantes : " + ", ".join(f"{column} ({count})") + "."` pour les compteurs > 0.

- `numeric_statistics` : résultat `{colonne: {"count","mean","std","min","25%","50%","75%","max"}}` (ou `{}`). Une seule colonne → bloc `metrics` titre `f"Statistiques · {col}"`, items `Effectif`, `Moyenne`, `Écart-type`, `Minimum`, `Médiane` (`50%`/`median`), `Maximum`; plusieurs colonnes → bloc `table` titre `Statistiques numériques`, colonnes `Colonne`, `Effectif`, `Moyenne`, `Écart-type`, `Minimum`, `Médiane`, `Maximum` ; synthèse single `f"La colonne {col} contient {count} valeurs ; moyenne {mean}, médiane {median}, minimum {min}, maximum {max}."` (flottants formatés avec virgule et 2 décimales), multi `f"Statistiques calculées pour {n} colonnes numériques."`, vide `"Aucune colonne numérique n’a été trouvée."` + `blocks=[]`.
- `categorical_summary` : résultat avec `categories` (liste `{value,count}`) → `metrics` titre `f"Résumé · {column}"` (`Effectif`=`row_count`, `Modalités distinctes`=`unique_count`, `Valeur la plus fréquente`=`label (count)`), puis `bars` titre `f"Répartition · {column}"`, items ≤ 20, `label` = `"Non renseigné"` si `value is None` sinon `str(value)`, `show`/display=`str(count)`, `share` relatif au max ; synthèse `f"Pour la colonne {column}, la modalité la plus fréquente est « {label} » ({count} occurrences)."`. Résultat sans `categories` (`{"columns": [...]}`) → `table` colonne `Colonne`, lignes `{"name": c}`, synthèse `f"{len(columns)} colonne(s) catégorielle(s)."`.
- `preview` : `table` titre `Aperçu des données`, colonnes = union ordonnée des clés de `rows`, lignes ≤ 20, `truncated = len(rows) > 20` ; synthèse `f"Aperçu des {n} premières lignes."` ; `rows` vide → `blocks=[]`, `"Aucune ligne à afficher."`.
- Outil non mappé : `blocks=[]`, synthèse `f"L’outil {label} a été exécuté."` (jamais de JSON). Mode local sans `tool_result`: `f"{notice} Aucune explication IA n’est fournie."`.
- Helpers : `_format_metric(value)` (`None`→`"—"`, bool→`"oui"`/`"non"`, int→`str`, float→`f"{v:.2f}".replace(".", ",")`, autres→`str`), `_table_block(...)`, tout résultat passe par `json_safe` avant mise en bloc/JSON.

- [ ] **Step 1: Write failing tests** dans `tests/test_assistant_presentation.py` :
  - `test_local_missing_values_sorted_synthesis_and_bars` : `AgentResult(answer='Résultat local : {"tool":"missing_values"}', tool_calls=[{"tool":"missing_values","arguments":{}}], mode="local", notice=UNAVAILABLE_REASON, tool_result={"missing_by_column":[{"column":"surface_m2","missing_count":905},{"column":"etage","missing_count":990}]})` → `mode=="local"`, `notice==UNAVAILABLE_REASON`, `answer=="Les colonnes les plus incomplètes sont etage (990), surface_m2 (905)."`, `blocks[0]["type"]=="bars"`, items `[etage, surface_m2]`, `share` étage `1.0` et surface `round(905/990,4)`, `tools==[{"name":"missing_values","label":"Valeurs manquantes","arguments":{}}]`, `"{" not in answer`.
  - `test_local_answer_never_reuses_json_answer` : `result.answer` contenant `SENTINEL_RAW_JSON` et `tool_result` different → texte reconstruit sans `SENTINEL_RAW_JSON`.

  - Tests par outil (assertions sur `blocks[0]`/`answer`/`tools`) : `test_dataset_summary_metrics`, `test_column_types_table`, `test_duplicates_metrics_and_bounded_preview_table`, `test_outliers_table_accepts_agent_and_expert_shapes` (échantillon visible dans le bloc), `test_numeric_statistics_single_and_multiple`, `test_categorical_summary_bars_none_label_non_renseigne`, `test_preview_table_bounds_and_truncated`, `test_unknown_tool_omits_blocks_without_json` (`blocks == []`, `"{" not in answer`).
  - `test_ollama_mode_preserves_answer_and_builds_blocks` : `mode="ollama"`, `notice=""`, `answer` conservé, `blocks` construits depuis `tool_result`, libellés français.
  - `test_local_without_tool_has_empty_blocks_and_tools` : `tool_calls=[]`, `tool_result=None` → `blocks==[]`, `tools==[]`, `answer` contient `notice` et `Aucune explication IA`.
  - `test_tables_and_bars_are_bounded` : 25 barres → 20 items ; 25 lignes preview → 20 lignes + `truncated is True`.
  - `test_error_result_raises` : `AgentResult(error="boom")` → `ValueError`.
- [ ] **Step 2: Run RED** : `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_assistant_presentation.py" -v` → `ModuleNotFoundError`.
- [ ] **Step 3: Implement** `packages/biai_core/biai_core/ai/assistant_presentation.py` selon les règles ci-dessus ; aucune dépendance UI/API.
- [ ] **Step 4: Verify GREEN** : même commande → tous PASS ; puis `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"` → tous verts.
- [ ] **Step 5: Commit**
```powershell
git add packages/biai_core/biai_core/ai/assistant_presentation.py tests/test_assistant_presentation.py
git commit -m "feat: add structured assistant presentation"
```

---

### Task 3: Bibliothèque locale de datasets (`DatasetLibrary`)

**Files:**
- Create: `packages/biai_core/biai_core/datasets/library.py`
- Test: `tests/test_dataset_library.py`

**Interfaces:**
- Consumes: `ArtifactStore` (`write_bytes`, `read_bytes`, `exists`), `LocalArtifactStore`, `load_dataset`, `MAX_FILE_SIZE`, `analyze_dataframe`, `calculate_quality_score`, `detect_duplicates`, `detect_outliers`, `detect_invalid_values`, `detect_useless_columns`, `detect_numeric_text_columns`, `recommend_questions`, `json_safe`.
- Produces (module `biai_core.datasets.library`) :
  - Exceptions : `DatasetNotFoundError(LookupError)`, `InvalidFilenameError(ValueError)`, `UnsupportedFormatError(ValueError)`, `FileTooLargeError(ValueError)`, `UnreadableFileError(ValueError)`.
  - `WORKSPACE_ID = "local"`.
  - `class DatasetLibrary` :
    - `__init__(self, store: ArtifactStore)`
    - `list_datasets(self) -> list[dict]` (résumés récents → anciens)
    - `get_dataset(self, dataset_id: str) -> dict`
    - `save_upload(self, filename: str, data: bytes) -> dict`
    - `load_dataframe(self, dataset_id: str) -> pd.DataFrame`
    - `overview(self, dataset_id: str) -> dict`
    - `quality(self, dataset_id: str) -> dict`
  - Résumé/manifeste = `{"id": uuid4().hex, "filename": str, "format": "csv"|"xlsx", "size_bytes": int, "row_count": int, "column_count": int, "created_at": UTC ISO avec suffixe "Z"}`.

**Règles :**
- Clés d’artefacts : `datasets/{id}/source.{csv|xlsx}`, `datasets/{id}/manifest.json`, index `datasets/index.json` (contenu `{"datasets": [résumés]}` préfixé du plus récent). Le nom original n’apparaît jamais dans une clé.
- `save_upload` : valider le nom (`strip`, non vide, ≤ 255 caractères, sans `/`, `\`, `..`, octets de contrôle, basename inchangé, racine non vide) sinon `InvalidFilenameError` ; extension `.csv`/`.xlsx` (insensible casse) sinon `UnsupportedFormatError` ; `len(data) > MAX_FILE_SIZE` sinon `FileTooLargeError` ; corps vide ou `load_dataset` qui échoue (toute exception) → `UnreadableFileError("Le fichier n’a pas pu être lu comme CSV ou XLSX.")`.
- Charger via un `BytesIO` portant `.name` et `.size` (la taille réelle de `data`), passer à `load_dataset`. Écrire source puis manifeste, puis mettre à jour l’index sous `threading.Lock` (préfixer, relire, écrire). `format` = extension sans point en minuscules.
- `dataset_id` valide = `^[0-9a-f]{32}$` ; sinon ou manifeste/source absent → `DatasetNotFoundError("Jeu de données introuvable.")`.
- `list_datasets` : relire l’index (absent → `[]`) et trier par `created_at` décroissant (tri stable : à égalité, ordre d’index conservé).
- `load_dataframe` : relire la source et rappeler `load_dataset` ; source illisible → `UnreadableFileError`.
- Toutes les réponses `overview`/`quality` passent par `json_safe` et doivent être sérialisables par `json.dumps(..., allow_nan=False)`.

<!-- NEXT -->
