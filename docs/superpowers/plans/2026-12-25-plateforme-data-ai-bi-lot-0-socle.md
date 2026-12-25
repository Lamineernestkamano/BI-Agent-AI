# Lot 0 — Socle modulaire (C) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extraire les moteurs existants dans un paquet Python sans interface, poser les premiers contrats et adaptateurs locaux (LLM, artefacts, métadonnées SQLite/Alembic) et exposer un squelette API FastAPI local, sans changer le comportement de Streamlit.

**Architecture:** Monorepo Python avec `packages/biai_core` (domaine pur, aucun import UI/API) et `apps/api/biai_api` (coquille FastAPI). Les modules historiques `app/*.py` deviennent de minces couches de compatibilité ; `app/app.py` et `app/views.py` importent directement `biai_core`. Les migrations Alembic appartiennent au paquet `biai_core` ; SQLite et le stockage d’artefacts sur disque sont les seuls adaptateurs locaux persistants du lot.

**Tech Stack:** Python ≥ 3.10 (`.venv` locale : 3.14.5), pandas, scikit-learn, FastAPI, Uvicorn, SQLAlchemy 2, Alembic, pydantic-settings, httpx (tests), unittest.

**Spec:** `docs/superpowers/specs/2026-12-25-plateforme-data-ai-bi-modulaire-design.md`

## Global Constraints

- Lot 0 = socle C uniquement : aucune nouvelle fonctionnalité produit dans Streamlit, aucun écran React, aucun worker, aucun installateur Windows.
- Les 121 tests existants restent inchangés et passent ; l’extraction conserve signatures, constantes, messages et comportement. Les tests existants exécutent le cœur via les couches de compatibilité `app/*`.
- `biai_core` n’importe jamais `streamlit`, `fastapi`, `starlette`, `uvicorn`, `plotly`, `app` ni `biai_api`.
- IA locale Ollama par défaut ; aucun fournisseur externe ; aucune ligne brute de DataFrame envoyée au LLM (invariants existants conservés).
- Aucun code Python ou expression pandas arbitraire généré par le LLM ; les registres d’outils typés existants sont déplacés tels quels.
- Dépendances déclarées une seule fois dans `pyproject.toml` : `alembic>=1.13,<2`, `fastapi>=0.115,<1`, `numpy>=2.0,<3`, `openpyxl>=3.1,<4`, `pandas>=2.2,<4`, `plotly>=5.24,<8`, `pydantic-settings>=2.0,<3`, `scikit-learn>=1.5,<2`, `sqlalchemy>=2.0,<3`, `streamlit>=1.40,<2`, `uvicorn>=0.30,<1` ; extra `dev` : `httpx>=0.27,<1`. `requirements.txt` devient `-e .`.
- Adaptateurs locaux du Lot 0 : SQLite pour les métadonnées (Alembic), répertoire local pour les artefacts, Ollama pour le LLM. File de tâches, vecteurs et secrets locaux arriveront avec les lots qui les consomment.
- La migration de base `0001_baseline` ne crée aucune table métier : elle établit seulement Alembic et `alembic_version`. Les premières tables métier appartiennent au Lot 1.
- API du Lot 0 : endpoints de santé uniquement, sans authentification ni données ; écoute `127.0.0.1:8000` par défaut ; aucun détail interne (chemin, URL, exception) dans les réponses d’erreur.
- Le stockage local exige une URL SQLite ; toute autre URL est refusée avant toute connexion. Aucune dépendance obligatoire à Docker, PostgreSQL, Redis ou un cloud.

## Review Focus

- Clé ou identifiant d’espace malveillant (`..`, chemin absolu, antislash, lecteur Windows, segment vide) : le stockage local doit répondre `ValueError` sans créer ni lire de fichier hors de sa racine. Test dans Task 5.
- Dépendance accidentelle du cœur à l’interface ou à l’API (Streamlit, FastAPI, Plotly) : `biai_core` doit rester importable sans ces paquets. Test AST dans Task 1, rejoué à chaque tâche.
- Migration sur base neuve avec répertoires parents absents, démarrage répété, downgrade puis upgrade, ou URL non SQLite : la migration doit être idempotente et refuser les autres bases sans fuite d’identifiants. Tests dans Task 6.
- Compatibilité des imports et des patches historiques (`from app.xxx import ...`, `patch("app.ollama_client.urlopen")`) après déplacement : les anciens chemins doivent continuer à fonctionner et atteindre le code du cœur. Tests d’identité et tests existants dans Task 4.
- Santé de l’API sur une panne de métadonnées : réponse `503` sans chemin, URL ou exception, et liaison par défaut sur la boucle locale. Tests dans Task 7.

---

## Structure des fichiers

```text
pyproject.toml                                      packaging unique (biai_core + biai_api)
requirements.txt                                    -> -e . (compatibilité)
packages/biai_core/biai_core/
  settings.py                                       Settings pydantic-settings (BIAI_*)
  contracts/llm.py                                  LLMProvider (Protocol)
  contracts/artifacts.py                            StoredArtifact, ArtifactStore (Protocol)
  adapters/local/artifacts.py                       LocalArtifactStore (écriture atomique, confinement)
  adapters/local/metadata.py                        moteur SQLite + upgrade/downgrade Alembic
  db/base.py                                        Base déclarative SQLAlchemy
  db/migrations/{env.py,script.py.mako,versions/0001_baseline.py}
  datasets/analyzer.py                              <- app/analyzer.py
  analytics/chart_recommender.py                    <- app/chart_recommender.py
  analytics/question_recommender.py                 <- app/question_recommender.py
  ml/supervised.py                                  <- app/ml_tools.py
  ai/ollama_client.py, agent.py, agent_tools.py,
     expert_registry.py, expert_tools.py,
     expert_router.py, expert_assistant.py          <- modules IA de app/
apps/api/biai_api/
  __init__.py, main.py, __main__.py                 create_app(settings), run(settings), app
  routes/health.py                                  GET /api/v1/health
app/                                                Streamlit + couches de compatibilité app/*.py
tests/test_core_*.py, test_settings.py,
      test_artifacts.py, test_metadata_migrations.py,
      test_api_health.py, test_streamlit_uses_core.py
```

Hors périmètre du lot : `apps/web`, `apps/worker`, `apps/desktop`, adaptateurs DuckDB/LanceDB/Redis/secrets, et toute table métier.

---

### Task 1: Monorepo, packaging et frontière du cœur

**Files:**
- Create: `pyproject.toml`, `packages/biai_core/biai_core/__init__.py`, `apps/api/biai_api/__init__.py`, `tests/test_core_boundaries.py`
- Modify: `requirements.txt`, `.gitignore`

**Interfaces:**
- Produces: distribution `bi-agent-ai==0.1.0` installable en éditable, paquets importables `biai_core` et `biai_api` ; découverte setuptools `where = ["packages/biai_core", "apps/api"]`, `include = ["biai_core*", "biai_api*"]` ; données de paquet `"biai_core.db.migrations" = ["script.py.mako"]`.

- [ ] **Step 1: Écrire le test de packaging et de frontière**

```python
# tests/test_core_boundaries.py
import ast
import unittest
from pathlib import Path

import biai_api
import biai_core

PROHIBITED = {"streamlit", "fastapi", "starlette", "uvicorn", "plotly", "app", "biai_api"}


class TestCoreBoundaries(unittest.TestCase):
    def test_packages_are_importable(self):
        self.assertTrue(biai_core.__file__)
        self.assertTrue(biai_api.__file__)

    def test_core_has_no_ui_or_api_imports(self):
        root = Path(__file__).resolve().parents[1] / "packages" / "biai_core"
        offenders = []
        for path in root.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module]
                for name in names:
                    if name.split(".")[0] in PROHIBITED:
                        offenders.append((str(path.relative_to(root)), name))
        self.assertEqual(offenders, [])
```

- [ ] **Step 2: Lancer le test pour vérifier l’échec**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_core_boundaries.py" -v`
Expected: FAIL avec `ModuleNotFoundError: No module named 'biai_core'`.

- [ ] **Step 3: Créer le packaging et les paquets**

Créer `pyproject.toml` avec `[build-system] requires = ["setuptools>=68"]`, `build-backend = "setuptools.build_meta"`, `[project] name = "bi-agent-ai"`, `version = "0.1.0"`, `requires-python = ">=3.10"`, les dépendances et l’extra `dev` des Global Constraints, `[tool.setuptools.packages.find] where = ["packages/biai_core", "apps/api"]`, `include = ["biai_core*", "biai_api*"]`, et `[tool.setuptools.package-data] "biai_core.db.migrations" = ["script.py.mako"]`. Remplacer `requirements.txt` par `-e .`. Ajouter `*.egg-info/`, `build/`, `dist/` à `.gitignore`. Créer les deux `__init__.py` avec un docstring de paquet.

- [ ] **Step 4: Installer le projet en éditable avec les dépendances de test**

Run: `.\.venv\Scripts\python.exe -m pip install -e ".[dev]"`
Expected: installation réussie, `bi-agent-ai` et `httpx` présents.

- [ ] **Step 5: Vérifier le test ciblé puis toute la suite**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_core_boundaries.py" -v`
Expected: PASS (2 tests).
Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"`
Expected: PASS (121 tests existants + 2 nouveaux, 0 échec).

- [ ] **Step 6: Commit**

```powershell
git add pyproject.toml requirements.txt .gitignore packages/biai_core/biai_core/__init__.py apps/api/biai_api/__init__.py tests/test_core_boundaries.py
git commit -m "build: package core and api from monorepo"
```

---

### Task 2: Extraction des moteurs données et analytiques

**Files:**
- Create: `packages/biai_core/biai_core/datasets/__init__.py`, `packages/biai_core/biai_core/datasets/analyzer.py`, `packages/biai_core/biai_core/analytics/__init__.py`, `packages/biai_core/biai_core/analytics/chart_recommender.py`, `packages/biai_core/biai_core/analytics/question_recommender.py`
- Modify (remplacer par des ré-exportations) : `app/analyzer.py`, `app/chart_recommender.py`, `app/question_recommender.py`
- Test: `tests/test_core_data_analytics.py`

**Interfaces:**
- Produces: `biai_core.datasets.analyzer` (toutes les fonctions publiques et constantes de `app/analyzer.py`), `biai_core.analytics.chart_recommender.recommend_charts`, `biai_core.analytics.question_recommender.recommend_questions`.
- Consumes: aucun symbole d’une autre tâche ; les modules historiques restent importables par les mêmes noms.

- [ ] **Step 1: Écrire le test d’identité des ré-exportations**

```python
# tests/test_core_data_analytics.py
import unittest

import app.analyzer as legacy_analyzer
import app.chart_recommender as legacy_chart
import app.question_recommender as legacy_question
from biai_core.analytics import chart_recommender as core_chart
from biai_core.analytics import question_recommender as core_question
from biai_core.datasets import analyzer as core_analyzer

ANALYZER_FUNCTIONS = (
    "load_dataset", "analyze_dataframe", "analyze_file", "detect_outliers",
    "summarize_immediate_diagnostics", "detect_invalid_values", "detect_useless_columns",
    "detect_duplicates", "calculate_quality_score", "detect_numeric_text_columns",
    "fill_missing_values",
)


class TestCoreDataAnalytics(unittest.TestCase):
    def test_analyzer_wrapper_reexports_core(self):
        for name in ANALYZER_FUNCTIONS:
            self.assertIs(getattr(legacy_analyzer, name), getattr(core_analyzer, name))
        self.assertEqual(legacy_analyzer.SUPPORTED_FORMATS, core_analyzer.SUPPORTED_FORMATS)
        self.assertEqual(legacy_analyzer.MAX_FILE_SIZE, core_analyzer.MAX_FILE_SIZE)

    def test_chart_wrapper_reexports_core(self):
        self.assertIs(legacy_chart.recommend_charts, core_chart.recommend_charts)

    def test_question_wrapper_reexports_core(self):
        self.assertIs(legacy_question.recommend_questions, core_question.recommend_questions)
```

- [ ] **Step 2: Lancer le test pour vérifier l’échec**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_core_data_analytics.py" -v`
Expected: FAIL avec `ModuleNotFoundError` sur un module `biai_core` (premier manquant : `biai_core.analytics`).

- [ ] **Step 3: Déplacer le code sans changement de comportement et créer les ré-exportations**

Déplacer le contenu de `app/analyzer.py` vers `packages/biai_core/biai_core/datasets/analyzer.py`, celui de `app/chart_recommender.py` vers `packages/biai_core/biai_core/analytics/chart_recommender.py`, et celui de `app/question_recommender.py` vers `packages/biai_core/biai_core/analytics/question_recommender.py`. Remplacer chaque fichier `app/` par une ré-exportation explicite des noms publics depuis `biai_core` (aucune copie de logique).

- [ ] **Step 4: Vérifier le test ciblé puis toute la suite**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_core_data_analytics.py" -v`
Expected: PASS (3 tests).
Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"`
Expected: PASS, 0 échec (les tests existants `test_analyzer`, `test_immediate_diagnostics`, `test_chart_recommender`, `test_question_recommender` valident le code du cœur via les ré-exportations).

- [ ] **Step 5: Commit**

```powershell
git add packages/biai_core/biai_core/datasets packages/biai_core/biai_core/analytics app/analyzer.py app/chart_recommender.py app/question_recommender.py tests/test_core_data_analytics.py
git commit -m "refactor: extract data and analytics engines into biai_core"
```

---

### Task 3: Extraction du workflow ML supervisé

**Files:**
- Create: `packages/biai_core/biai_core/ml/__init__.py`, `packages/biai_core/biai_core/ml/supervised.py`
- Modify : `app/ml_tools.py` (ré-exportations uniquement)
- Test: `tests/test_core_ml.py`

**Interfaces:**
- Produces: `biai_core.ml.supervised` avec `SEED`, `MIN_ROWS`, `MIN_CLASS_ROWS`, `CLASSIFICATION_LABEL_KINDS`, `validate_test_size(test_size)`, `validate_supervised_task(df, target, features, task)`, `train_supervised_model(df, target, features, task, test_size=0.2, model=None)`, `predict_supervised_model(result, values)`.
- Consumes: aucun symbole d’une autre tâche.

- [ ] **Step 1: Écrire le test d’identité**

```python
# tests/test_core_ml.py
import unittest

import app.ml_tools as legacy_ml
from biai_core.ml import supervised


class TestCoreMl(unittest.TestCase):
    def test_ml_wrapper_reexports_core(self):
        for name in ("validate_test_size", "validate_supervised_task",
                     "train_supervised_model", "predict_supervised_model"):
            self.assertIs(getattr(legacy_ml, name), getattr(supervised, name))
        for name in ("SEED", "MIN_ROWS", "MIN_CLASS_ROWS", "CLASSIFICATION_LABEL_KINDS"):
            self.assertEqual(getattr(legacy_ml, name), getattr(supervised, name))
```

- [ ] **Step 2: Lancer le test pour vérifier l’échec**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_core_ml.py" -v`
Expected: FAIL avec `ModuleNotFoundError: No module named 'biai_core.ml'`.

- [ ] **Step 3: Déplacer `app/ml_tools.py` vers `biai_core/ml/supervised.py` et réduire `app/ml_tools.py` aux ré-exportations publiques**

Aucune modification de comportement, de seed, de seuils ni de messages.

- [ ] **Step 4: Vérifier le test ciblé puis toute la suite**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_core_ml.py" -v`
Expected: PASS (1 test).
Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"`
Expected: PASS, 0 échec (les 12 tests `test_ml_tools` existants s’exécutent sur le code du cœur).

- [ ] **Step 5: Commit**

```powershell
git add packages/biai_core/biai_core/ml app/ml_tools.py tests/test_core_ml.py
git commit -m "refactor: extract supervised ML workflow into biai_core"
```

---

### Task 4: Extraction de l’IA locale, des experts et compatibilité des imports

**Files:**
- Create: `packages/biai_core/biai_core/contracts/__init__.py`, `packages/biai_core/biai_core/contracts/llm.py`, `packages/biai_core/biai_core/ai/__init__.py`, `packages/biai_core/biai_core/ai/ollama_client.py`, `agent.py`, `agent_tools.py`, `expert_registry.py`, `expert_tools.py`, `expert_router.py`, `expert_assistant.py`
- Modify : `app/ollama_client.py`, `app/agent.py`, `app/agent_tools.py`, `app/expert_registry.py`, `app/expert_tools.py`, `app/expert_router.py`, `app/expert_assistant.py`
- Test: `tests/test_core_ai.py`

**Interfaces:**
- Produces: `LLMProvider` (`@runtime_checkable Protocol`, méthode `chat(self, messages: list[dict[str, str]]) -> str`) ; `OllamaClient(url=None, model=None, timeout_seconds=120, opener=None)` avec méthode privée `_open(request, timeout)` utilisant `(self._opener or urlopen)(request, timeout=timeout)` ; déplacement de tous les modules IA dans `biai_core.ai` avec imports relatifs internes (`..datasets.analyzer` pour `agent_tools`).
- Consumes: `biai_core.datasets.analyzer`.

- [ ] **Step 1: Écrire les tests de contrat, de patch du cœur et de compatibilité**

```python
# tests/test_core_ai.py
import io
import json
import unittest
from unittest.mock import patch

import app.agent as legacy_agent
import app.agent_tools as legacy_agent_tools
import app.expert_assistant as legacy_assistant
import app.expert_registry as legacy_registry
import app.expert_router as legacy_router
import app.expert_tools as legacy_tools
import app.ollama_client as legacy_ollama
from biai_core.ai import agent as core_agent
from biai_core.ai import expert_assistant as core_assistant
from biai_core.ai import expert_registry as core_registry
from biai_core.ai import expert_router as core_router
from biai_core.ai import expert_tools as core_tools
from biai_core.ai import ollama_client as core_ollama
from biai_core.ai.ollama_client import OllamaClient
from biai_core.contracts.llm import LLMProvider


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


class TestCoreAi(unittest.TestCase):
    def test_ollama_client_satisfies_llm_provider(self):
        self.assertIsInstance(OllamaClient(), LLMProvider)

    @patch("biai_core.ai.ollama_client.urlopen")
    def test_core_ollama_uses_core_urlopen_patch_path(self, urlopen):
        payload = json.dumps({"message": {"role": "assistant", "content": "ok"}, "done": True})
        urlopen.return_value = FakeResponse(payload.encode("utf-8") + b"\n")
        self.assertEqual(
            OllamaClient().chat([{"role": "user", "content": "Bonjour"}]),
            "ok",
        )

    def test_wrappers_share_core_symbols(self):
        self.assertIs(legacy_assistant.ExpertAssistant, core_assistant.ExpertAssistant)
        self.assertIs(legacy_agent.DataAnalysisAgent, core_agent.DataAnalysisAgent)
        self.assertIs(legacy_agent.OllamaTimeoutError, core_ollama.OllamaTimeoutError)
        self.assertIs(legacy_ollama.OllamaUnavailableError, core_ollama.OllamaUnavailableError)
        self.assertIs(legacy_registry.EXPERTS, core_registry.EXPERTS)
        self.assertIs(legacy_tools.ExpertTools, core_tools.ExpertTools)
        self.assertIs(legacy_router.ExpertRouter, core_router.ExpertRouter)
        self.assertIs(legacy_agent_tools.ToolRegistry, core_agent_tools.ToolRegistry)
```

- [ ] **Step 2: Lancer les tests pour vérifier l’échec**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_core_ai.py" -v`
Expected: FAIL avec `ModuleNotFoundError` sur un module `biai_core` (premier manquant : `biai_core.ai`).

- [ ] **Step 3: Déplacer les modules IA et créer le contrat LLM**

Créer `contracts/llm.py` avec `LLMProvider` (`@runtime_checkable`, `chat(self, messages) -> str`). Déplacer le contenu de chaque module IA de `app/` vers `biai_core/ai/` en remplaçant les blocs `try/except ImportError` par les imports relatifs du paquet. Ajouter `opener=None` à `OllamaClient.__init__`, stocker `self._opener = opener`, remplacer l’appel direct `urlopen(...)` par `self._open(request, self.timeout_seconds)`, et définir `_open(self, request, timeout)` qui appelle `(self._opener or urlopen)(request, timeout=timeout)`.

- [ ] **Step 4: Créer les couches de compatibilité `app/`**

Ré-exportation explicite des symboles publics identiques à ceux d’avant déplacement : `app/agent.py` ré-exporte aussi `OllamaResponseError`, `OllamaTimeoutError`, `OllamaUnavailableError`, `AgentResult`, `HISTORY_LIMIT`, `MAX_HISTORY_CONTENT`, `MAX_EXPLANATION_CHARS`, `UNAVAILABLE_REASON`, `TIMEOUT_REASON`, `bounded_history`, `format_outlier_summary`, `format_explanation_payload`, `DataAnalysisAgent`. `app/ollama_client.py` ré-exporte les mêmes exceptions et définit :

```python
from urllib.request import urlopen

from biai_core.ai.ollama_client import (
    OllamaClient as _CoreOllamaClient,
    OllamaModelNotFoundError,
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)


class OllamaClient(_CoreOllamaClient):
    def __init__(self, url=None, model=None, timeout_seconds=120):
        super().__init__(
            url=url,
            model=model,
            timeout_seconds=timeout_seconds,
            opener=lambda request, timeout: urlopen(request, timeout=timeout),
        )
```

Les autres wrappers ré-exportent exactement les noms publics déjà présents (`ExpertTools`, alias `ExpertToolRegistry`/`ToolRegistry`, `execute_expert_tool`, `MAX_ITEMS`, `json_safe` ; `EXPERTS`, `EXPERT_REGISTRY`, `get_expert`, `list_experts` ; `ExpertRouter`, `route_expert`, `validate_routing_json` ; `ExpertAssistant`, `local_fallback_tool`, `ML_BLOCKED_TOOLS`, `ML_FORM_MESSAGE`, `HISTORY_LIMIT`, `MAX_HISTORY_CONTENT`, `UNAVAILABLE_REASON`, `TIMEOUT_REASON` ; `ToolRegistry`, `json_safe`).

- [ ] **Step 5: Vérifier les tests ciblés puis toute la suite**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_core_ai.py" -v`
Expected: PASS (3 tests).
Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"`
Expected: PASS, 0 échec ; en particulier `test_ollama_client` (patch `app.ollama_client.urlopen`) et `test_expert_assistant` (patch `ExpertTools.execute`) passent sans modification.

- [ ] **Step 6: Commit**

```powershell
git add packages/biai_core/biai_core/contracts packages/biai_core/biai_core/ai app/ollama_client.py app/agent.py app/agent_tools.py app/expert_registry.py app/expert_tools.py app/expert_router.py app/expert_assistant.py tests/test_core_ai.py
git commit -m "refactor: extract local AI and expert engines into biai_core"
```

---

### Task 5: Réglages locaux, contrat et adaptateur local d’artefacts

**Files:**
- Create: `packages/biai_core/biai_core/settings.py`, `packages/biai_core/biai_core/contracts/artifacts.py`, `packages/biai_core/biai_core/adapters/__init__.py`, `packages/biai_core/biai_core/adapters/local/__init__.py`, `packages/biai_core/biai_core/adapters/local/artifacts.py`
- Test: `tests/test_settings.py`, `tests/test_artifacts.py`

**Interfaces:**
- Produces : `Settings(BaseSettings)` avec `env_prefix="BIAI_"`, champs `data_dir: Path = Path.home() / ".bi-agent-ai"`, `database_url: str | None = None`, `api_host: str = "127.0.0.1"`, `api_port: int = 8000`, propriétés `artifacts_dir -> Path` (`data_dir / "artifacts"`) et `resolved_database_url -> str` (`database_url` si fourni, sinon `sqlite:///{ (data_dir / "metadata.db").as_posix() }`).
- Produces : `StoredArtifact(workspace_id: str, key: str, size_bytes: int)` (`@dataclass(frozen=True)`), `ArtifactStore` (`@runtime_checkable Protocol` : `write_bytes(workspace_id, key, data) -> StoredArtifact`, `read_bytes(workspace_id, key) -> bytes`, `exists(workspace_id, key) -> bool`), `LocalArtifactStore(root: str | Path)`.
- Validation `LocalArtifactStore` : identifiant d’espace `^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$` ; clé ≤ 512 caractères, séparateur `/`, 1 à 16 segments chacun `^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$` (donc pas de `..`, `.`, anticlash, `:`, segment vide, ni chemin absolu) ; après résolution, le chemin cible doit rester sous `root.resolve()`.
- Écriture : répertoires parents créés, fichier temporaire dans le répertoire cible puis `os.replace`, nettoyage du temporaire en cas d’échec ; lecture absente : `FileNotFoundError` ; `exists` renvoie `False` pour une clé valide absente et lève `ValueError` pour une entrée invalide.

- [ ] **Step 1: Écrire les tests de réglages et de stockage**

```python
# tests/test_settings.py
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from biai_core.settings import Settings


class TestSettings(unittest.TestCase):
    def test_defaults_are_local_and_loopback(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"BIAI_DATA_DIR": tmp}, clear=True):
                settings = Settings()
        self.assertEqual(settings.api_host, "127.0.0.1")
        self.assertEqual(settings.api_port, 8000)
        self.assertEqual(settings.data_dir, Path(tmp))
        self.assertEqual(settings.artifacts_dir, Path(tmp) / "artifacts")
        self.assertEqual(settings.resolved_database_url, f"sqlite:///{(Path(tmp) / 'metadata.db').as_posix()}")

    def test_explicit_database_url_overrides_derived(self):
        settings = Settings(data_dir=Path("ignored"), database_url="sqlite:///custom.db")
        self.assertEqual(settings.resolved_database_url, "sqlite:///custom.db")

    def test_env_prefix_overrides_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"BIAI_DATA_DIR": tmp, "BIAI_API_PORT": "9001", "BIAI_API_HOST": "127.0.0.1"}
            with patch.dict(os.environ, env, clear=True):
                settings = Settings()
        self.assertEqual(settings.api_port, 9001)
        self.assertEqual(settings.data_dir, Path(tmp))
```

```python
# tests/test_artifacts.py
import tempfile
import unittest
from pathlib import Path

from biai_core.adapters.local.artifacts import LocalArtifactStore
from biai_core.contracts.artifacts import ArtifactStore, StoredArtifact


class TestLocalArtifactStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "artifacts"
        self.store = LocalArtifactStore(self.root)

    def test_roundtrip_is_isolated_by_workspace(self):
        self.assertIsInstance(self.store, ArtifactStore)
        first = self.store.write_bytes("ws-a", "datasets/d1/data.bin", b"alpha")
        self.store.write_bytes("ws-b", "datasets/d1/data.bin", b"beta")
        self.assertEqual(first, StoredArtifact("ws-a", "datasets/d1/data.bin", 5))
        self.assertEqual(self.store.read_bytes("ws-a", "datasets/d1/data.bin"), b"alpha")
        self.assertEqual(self.store.read_bytes("ws-b", "datasets/d1/data.bin"), b"beta")
        self.assertTrue(self.store.exists("ws-a", "datasets/d1/data.bin"))

    def test_write_is_atomic_and_overwrites_without_leftovers(self):
        self.store.write_bytes("ws", "table.bin", b"old")
        result = self.store.write_bytes("ws", "table.bin", b"new-content")
        self.assertEqual(self.store.read_bytes("ws", "table.bin"), b"new-content")
        self.assertEqual(result.size_bytes, 11)
        files = [path.name for path in (self.root / "ws").rglob("*") if path.is_file()]
        self.assertEqual(files, ["table.bin"])

    def test_rejects_workspace_and_key_traversal(self):
        bad_workspaces = ("", "../ws", "ws/sub", "ws\\sub", "C:ws", "a" * 65)
        bad_keys = ("", "/abs", "../escape", "a/../../b", "a\\b", "C:evil", "a//b", ".hidden", "a/")
        for workspace_id in bad_workspaces:
            with self.subTest(workspace=workspace_id, op="write"), self.assertRaises(ValueError):
                self.store.write_bytes(workspace_id, "valid.bin", b"x")
            with self.subTest(workspace=workspace_id, op="read"), self.assertRaises(ValueError):
                self.store.read_bytes(workspace_id, "valid.bin")
            with self.subTest(workspace=workspace_id, op="exists"), self.assertRaises(ValueError):
                self.store.exists(workspace_id, "valid.bin")
        for key in bad_keys:
            with self.subTest(key=key, op="write"), self.assertRaises(ValueError):
                self.store.write_bytes("ws", key, b"x")
            with self.subTest(key=key, op="read"), self.assertRaises(ValueError):
                self.store.read_bytes("ws", key)
            with self.subTest(key=key, op="exists"), self.assertRaises(ValueError):
                self.store.exists("ws", key)
        self.assertEqual([path for path in self.root.rglob("*") if path.is_file()], [])
        self.assertFalse((self.root.parent / "escape").exists())

    def test_missing_key_reads_raise_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            self.store.read_bytes("ws", "missing.bin")
        self.assertFalse(self.store.exists("ws", "missing.bin"))
```

- [ ] **Step 2: Lancer les tests pour vérifier l’échec**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_settings.py" -v`
Expected: FAIL avec `ModuleNotFoundError: No module named 'biai_core.settings'`.
Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_artifacts.py" -v`
Expected: FAIL avec `ModuleNotFoundError: No module named 'biai_core.adapters'`.

- [ ] **Step 3: Implémenter `Settings`, les contrats et `LocalArtifactStore`**

Implémenter les signatures et validations des Interfaces. L’écriture atomique passe par `tempfile.NamedTemporaryFile(dir=target.parent, prefix=".tmp-", delete=False)`, puis `os.replace` ; supprimer le temporaire en cas d’exception. La résolution vérifie `candidate.is_relative_to(self.root)`.

- [ ] **Step 4: Vérifier les tests ciblés puis toute la suite**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_settings.py" -v`
Expected: PASS (3 tests).
Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_artifacts.py" -v`
Expected: PASS (4 tests).
Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"`
Expected: PASS, 0 échec.

- [ ] **Step 5: Commit**

```powershell
git add packages/biai_core/biai_core/settings.py packages/biai_core/biai_core/contracts/artifacts.py packages/biai_core/biai_core/adapters tests/test_settings.py tests/test_artifacts.py
git commit -m "feat: add local settings and artifact storage adapter"
```

---

### Task 6: Métadonnées SQLite et migrations Alembic

**Files:**
- Create: `packages/biai_core/biai_core/db/__init__.py`, `packages/biai_core/biai_core/db/base.py`, `packages/biai_core/biai_core/db/migrations/__init__.py`, `packages/biai_core/biai_core/db/migrations/env.py`, `packages/biai_core/biai_core/db/migrations/script.py.mako`, `packages/biai_core/biai_core/db/migrations/versions/__init__.py`, `packages/biai_core/biai_core/db/migrations/versions/0001_baseline.py`, `packages/biai_core/biai_core/adapters/local/metadata.py`
- Test: `tests/test_metadata_migrations.py`

**Interfaces:**
- Produces: `create_metadata_engine(database_url: str) -> Engine` (valide le backend SQLite avant création, crée les répertoires parents d’un fichier SQLite, active `PRAGMA foreign_keys=ON` à chaque connexion, `check_same_thread=False`) ; `upgrade_database(database_url: str, revision: str = "head") -> None` ; `downgrade_database(database_url: str, revision: str = "base") -> None`.
- Migration `0001_baseline` : `revision = "0001_baseline"`, `down_revision = None`, `upgrade()` et `downgrade()` sans opération SQL ; `env.py` récupère le moteur via `config.attributes["engine"]` et configure `target_metadata = Base.metadata`, `render_as_batch=True`.
- `Settings` et `ArtifactStore` de Task 5 ne changent pas.

- [ ] **Step 1: Écrire les tests de migration**

```python
# tests/test_metadata_migrations.py
import tempfile
import unittest
from pathlib import Path

from alembic.runtime.migration import MigrationContext

from biai_core.adapters.local.metadata import (
    create_metadata_engine,
    downgrade_database,
    upgrade_database,
)


def current_revision(database_url):
    engine = create_metadata_engine(database_url)
    try:
        with engine.connect() as connection:
            return MigrationContext.configure(connection).get_current_revision()
    finally:
        engine.dispose()


class TestMetadataMigrations(unittest.TestCase):
    def test_upgrade_downgrade_and_idempotence_on_fresh_sqlite(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "nested" / "metadata.db"
            url = f"sqlite:///{db_path.as_posix()}"
            upgrade_database(url)
            self.assertEqual(current_revision(url), "0001_baseline")
            upgrade_database(url)
            self.assertEqual(current_revision(url), "0001_baseline")
            downgrade_database(url, "base")
            self.assertIsNone(current_revision(url))
            upgrade_database(url)
            self.assertEqual(current_revision(url), "0001_baseline")
            self.assertTrue(db_path.is_file())

    def test_non_sqlite_url_is_rejected_without_leaking_credentials(self):
        url = "postgresql+psycopg://user:secret@db.example/app"
        for action in (create_metadata_engine, upgrade_database, downgrade_database):
            with self.subTest(action=action.__name__), self.assertRaises(ValueError) as context:
                action(url)
            self.assertNotIn("secret", str(context.exception))

    def test_sqlite_foreign_keys_are_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            url = f"sqlite:///{(Path(tmp) / 'metadata.db').as_posix()}"
            engine = create_metadata_engine(url)
            try:
                with engine.connect() as connection:
                    self.assertEqual(connection.exec_driver_sql("PRAGMA foreign_keys").scalar(), 1)
            finally:
                engine.dispose()
```

- [ ] **Step 2: Lancer le test pour vérifier l’échec**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_metadata_migrations.py" -v`
Expected: FAIL avec `ModuleNotFoundError: No module named 'biai_core.adapters.local.metadata'`.

- [ ] **Step 3: Implémenter la base, les migrations et le moteur SQLite**

Créer `Base(DeclarativeBase)` dans `db/base.py`. `metadata.py` utilise `make_url` pour vérifier `url.get_backend_name() == "sqlite"` avant toute création de moteur ; toute URL invalide ou non SQLite lève un `ValueError` au message générique (sans recopier l’URL) avec `from None` pour ne pas chaîner les détails ; `_run_migrations` crée le moteur, passe `config = Config()`, `config.set_main_option("script_location", str(_MIGRATIONS_DIR))`, `config.attributes["engine"] = engine`, exécute `command.upgrade` ou `command.downgrade`, puis dispose le moteur dans `finally`. `_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "db" / "migrations"`. `env.py` exécute les migrations en ligne sur la connexion du moteur fourni.

- [ ] **Step 4: Vérifier test ciblé, suite complète et contenu de la roue**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_metadata_migrations.py" -v`
Expected: PASS (3 tests).
Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"`
Expected: PASS, 0 échec.
Run: `.\.venv\Scripts\python.exe -m pip wheel --no-deps -w build .`
Expected: roue `bi_agent_ai-0.1.0-py3-none-any.whl` créée ; vérifier avec `zipfile` qu’elle contient `biai_core/db/migrations/versions/0001_baseline.py` et `biai_core/db/migrations/script.py.mako`.

- [ ] **Step 5: Commit**

```powershell
git add packages/biai_core/biai_core/db packages/biai_core/biai_core/adapters/local/metadata.py tests/test_metadata_migrations.py
git commit -m "feat: add SQLite metadata adapter and Alembic baseline migration"
```

---

### Task 7: Squelette API FastAPI local

**Files:**
- Create: `apps/api/biai_api/main.py`, `apps/api/biai_api/__main__.py`, `apps/api/biai_api/routes/__init__.py`, `apps/api/biai_api/routes/health.py`
- Test: `tests/test_api_health.py`

**Interfaces:**
- Produces: `create_app(settings: Settings | None = None) -> FastAPI`, `run(settings: Settings | None = None) -> None`, variable module `app = create_app()` ; route `GET /api/v1/health` ; modèles Pydantic `HealthResponse(status: Literal["ok", "error"], checks: dict[str, Literal["ok", "error"]])`.
- Lifespan : `upgrade_database(settings.resolved_database_url)`, création du moteur via `create_metadata_engine`, création du répertoire `settings.artifacts_dir` (`mkdir(parents=True, exist_ok=True)`), création de `LocalArtifactStore(settings.artifacts_dir)`, stockage dans `app.state.metadata_engine` et `app.state.artifact_store`, `app.state.settings` contient les réglages ; à l’arrêt, disposer le moteur créé au démarrage (référence locale, pas `app.state.metadata_engine`) pour qu’un remplacement de `app.state.metadata_engine` en test ne casse pas l’arrêt.
- Health : lit `request.app.state.metadata_engine` et `request.app.state.settings.artifacts_dir` à chaque requête, vérifie `SELECT 1` via le moteur et l’existence du répertoire d’artefacts ; `200` avec `{"status":"ok","checks":{"metadata":"ok","artifacts":"ok"}}` si tout va bien, sinon `503` avec les checks en `"error"`, sans aucune exception, URL ou chemin dans la réponse. `run` appelle `uvicorn.run(create_app(settings), host=settings.api_host, port=settings.api_port)`.

- [ ] **Step 1: Écrire les tests API**

```python
# tests/test_api_health.py
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import biai_api.main as api_main
from biai_api.main import create_app
from biai_core.settings import Settings


class TestApiHealth(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data_dir = Path(self.tmp.name) / "data"
        self.settings = Settings(data_dir=self.data_dir, database_url=None)

    def test_health_runs_migrations_and_reports_local_checks(self):
        with TestClient(create_app(self.settings)) as client:
            response = client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "status": "ok",
            "checks": {"metadata": "ok", "artifacts": "ok"},
        })
        self.assertTrue((self.data_dir / "metadata.db").is_file())
        self.assertTrue((self.data_dir / "artifacts").is_dir())

    def test_health_failure_returns_503_without_leaking_details(self):
        class BrokenEngine:
            def connect(self):
                raise RuntimeError("sqlite:///secret/path")

        app = create_app(self.settings)
        with TestClient(app) as client:
            app.state.metadata_engine = BrokenEngine()
            response = client.get("/api/v1/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["status"], "error")
        self.assertEqual(response.json()["checks"], {"metadata": "error", "artifacts": "ok"})
        self.assertNotIn("secret", response.text.lower())
        self.assertNotIn(str(self.data_dir), response.text)

    def test_openapi_lists_versioned_health_route(self):
        with TestClient(create_app(self.settings)) as client:
            response = client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        spec = response.json()
        self.assertEqual(spec["info"]["title"], "BI Agent AI API")
        self.assertIn("/api/v1/health", spec["paths"])

    def test_run_binds_loopback_by_default(self):
        with patch.dict(os.environ, {"BIAI_DATA_DIR": str(self.data_dir)}, clear=True):
            settings = Settings()
        with patch("biai_api.main.uvicorn.run") as uvicorn_run:
            api_main.run(settings)
        self.assertEqual(uvicorn_run.call_args.kwargs["host"], "127.0.0.1")
        self.assertEqual(uvicorn_run.call_args.kwargs["port"], 8000)
```

- [ ] **Step 2: Lancer le test pour vérifier l’échec**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_api_health.py" -v`
Expected: FAIL avec `ModuleNotFoundError: No module named 'biai_api.main'`.

- [ ] **Step 3: Implémenter l’application et les routes de santé**

Implémenter `create_app`, `run`, `__main__.py` (`run()`), le routeur et les modèles. Dans le lifespan, capturer `engine = create_metadata_engine(...)`, l’exposer via `app.state.metadata_engine`, créer `settings.artifacts_dir` avant de construire `LocalArtifactStore`, puis dans `finally` appeler `engine.dispose()` sur cette référence locale. Dans `health.py`, lire le moteur et les réglages depuis `request.app.state` à chaque requête, entourer la requête de santé (`SELECT 1` sur `metadata_engine` et `artifacts_dir.is_dir()`) de `try/except Exception` et ne jamais journaliser ni renvoyer l’exception ; renvoyer `JSONResponse(status_code=503, content=payload)` en cas d’échec. Monter le routeur avec `prefix="/api/v1"`. Donner à l’application le titre OpenAPI `BI Agent AI API`.

- [ ] **Step 4: Vérifier les tests ciblés puis toute la suite**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_api_health.py" -v`
Expected: PASS (4 tests).
Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"`
Expected: PASS, 0 échec.

- [ ] **Step 5: Commit**

```powershell
git add apps/api/biai_api/main.py apps/api/biai_api/__main__.py apps/api/biai_api/routes tests/test_api_health.py
git commit -m "feat: add local FastAPI health skeleton"
```

---

### Task 8: Streamlit directement branché sur le cœur, documentation et vérification finale

**Files:**
- Modify: `app/app.py`, `app/views.py`, `README.md`
- Test: `tests/test_streamlit_uses_core.py`

**Interfaces:**
- Consumes: tous les modules `biai_core` extraits et l’API locale de Task 7.
- Produces: `app/app.py` et `app/views.py` importent le cœur directement ; les modules `app/*` déplacés restent des couches de compatibilité importables ; README à jour.

- [ ] **Step 1: Écrire le test vérifiant que Streamlit n’importe plus les modules déplacés**

```python
# tests/test_streamlit_uses_core.py
import ast
import unittest
from pathlib import Path

import app.views as views
from biai_core.ai.expert_assistant import ExpertAssistant
from biai_core.ml.supervised import train_supervised_model

LEGACY_MODULES = {
    "analyzer", "chart_recommender", "question_recommender", "ml_tools",
    "ollama_client", "agent", "agent_tools", "expert_assistant",
    "expert_registry", "expert_router", "expert_tools",
}


class TestStreamlitUsesCore(unittest.TestCase):
    def test_views_exports_core_objects(self):
        self.assertIs(views.ExpertAssistant, ExpertAssistant)
        self.assertIs(views.train_supervised_model, train_supervised_model)

    def test_streamlit_entrypoints_do_not_import_legacy_engine_modules(self):
        root = Path(__file__).resolve().parents[1]
        for relative in ("app/app.py", "app/views.py"):
            tree = ast.parse((root / relative).read_text(encoding="utf-8"))
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.split(".")[0])
            self.assertEqual(imported & LEGACY_MODULES, set(), relative)
```

- [ ] **Step 2: Lancer le test pour vérifier l’échec**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_streamlit_uses_core.py" -v`
Expected: FAIL : `app/app.py` et `app/views.py` importent encore `analyzer`, `expert_assistant`, `ml_tools`, etc.

- [ ] **Step 3: Rebrancher `app/app.py` et `app/views.py` sur `biai_core`**

Remplacer les imports des moteurs par les imports absolus `biai_core.*` (`biai_core.datasets.analyzer`, `biai_core.analytics.*`, `biai_core.ai.*`, `biai_core.ml.supervised`). Conserver les imports locaux Streamlit (`agent_ui`, `session_storage`, `ui_shell`, `views`) avec leur repli existant. Ne modifier aucun rendu, libellé ou comportement d’écran. Ne pas toucher aux fichiers de compatibilité `app/analyzer.py`, `app/ml_tools.py`, etc.

- [ ] **Step 4: Vérifier le test ciblé et toute la suite**

Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_streamlit_uses_core.py" -v`
Expected: PASS (2 tests).
Run: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"`
Expected: PASS, 0 échec.

- [ ] **Step 5: Mettre à jour `README.md`**

Remplacer la liste de dépendances de `requirements.txt` par `pyproject.toml` ; garder Python ≥ 3.10 et Ollama optionnel. Mettre l’installation à jour avec `python -m pip install -e ".[dev]"` (et préciser que `requirements.txt` contient `-e .`). Ajouter une section « Structure du dépôt » (`packages/biai_core`, `apps/api`, `app/` Streamlit transitoire). Ajouter une section « API locale (socle C) » : lancement `python -m biai_api`, santé `http://127.0.0.1:8000/api/v1/health`, OpenAPI `http://127.0.0.1:8000/openapi.json`, variables `BIAI_DATA_DIR`, `BIAI_DATABASE_URL`, `BIAI_API_HOST`, `BIAI_API_PORT` avec leurs valeurs par défaut, avertissement « API de santé locale sans authentification ni données : ne pas l’exposer sur le réseau ». Ajouter la commande de test `python -m unittest discover -s tests -p "test*.py"`.

- [ ] **Step 6: Vérifier le démarrage réel de l’API et de Streamlit**

Run (terminal 1): `.\.venv\Scripts\python.exe -m biai_api`
Run (terminal 2): `Invoke-RestMethod http://127.0.0.1:8000/api/v1/health`
Expected: réponse `status=ok`, `checks.metadata=ok`, `checks.artifacts=ok` ; arrêter le serveur.
Run (terminal 1): `.\.venv\Scripts\python.exe -m streamlit run app/app.py --server.headless true --server.port 8511`
Run (terminal 2): `Invoke-WebRequest http://127.0.0.1:8511/_stcore/health | Select-Object -ExpandProperty StatusCode`
Expected: `200` ; les six entrées de navigation inchangées restent vérifiées par `tests/test_ui_shell.py` (déjà exécuté à l’étape 4) ; arrêter les deux serveurs de test.

- [ ] **Step 7: Commits**

```powershell
git add app/app.py app/views.py tests/test_streamlit_uses_core.py
git commit -m "refactor: import Streamlit views from biai_core"
git add README.md
git commit -m "docs: document modular core and local API setup"
```

---

## Auto-revue du plan

- **Couverture du spec (Lot 0)** : packaging/monorepo (Task 1), extraction comportement-équivalente des moteurs et tests existants (Tasks 2–4), contrats et adaptateurs locaux LLM/artefacts/métadonnées (Tasks 4–6), migrations SQLite/Alembic (Task 6), squelette API local (Task 7), Streamlit inchangé et documenté (Task 8). Les briques web React, worker, file de tâches, vecteurs et secrets sont hors Lot 0 et rattachées aux lots consommateurs.
- **Étapes** : chaque étape est une action vérifiable (test rouge, implémentation, test vert, commit) ; aucun corps de fonction n’est transcrit, seulement signatures, valeurs et assertions.
- **Cohérence des types** : `Settings`, `ArtifactStore`, `LocalArtifactStore`, `StoredArtifact`, `LLMProvider`, `OllamaClient(opener=...)`, `create_metadata_engine`, `upgrade_database`, `downgrade_database`, `create_app`, `run` et `app.state.*` sont nommés de façon identique dans les interfaces, tests et tâches consommatrices.
- **Review Focus** : chaque ligne possède un test dans la tâche propriétaire (Task 5, Task 1, Task 6, Task 4, Task 7).
- **Proportion** : le plan décrit des décisions et des tests ; l’implémentation réutilise le code existant par déplacement pour les modules `app/*`.
