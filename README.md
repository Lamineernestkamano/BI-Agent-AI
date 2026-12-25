# BI Agent AI

Application Streamlit locale pour analyser des fichiers CSV/XLSX, afficher les diagnostics de qualité, interroger les données avec un agent local Ollama et mobiliser six experts spécialisés (Analyst, Data Scientist, Machine Learning, Qualité, BI, Statistique).

## Prérequis

- Windows 10/11
- Python 3.10 ou supérieur
- Dépendances Python déclarées dans `pyproject.toml` (packaging unique pour `biai_core` et `biai_api` : Streamlit, pandas, Plotly, openpyxl, scikit-learn, FastAPI, Uvicorn, SQLAlchemy, Alembic, pydantic-settings ; extra `dev` : `httpx` pour les tests)
- Ollama (optionnel) pour le chat agentique, le chat expert et le routage ; les analyses locales et le Machine Learning fonctionnent sans Ollama

## Installation

Depuis PowerShell :

```powershell
cd C:\BI-Agent-AI
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

`requirements.txt` contient `-e .` et reste utilisable pour une installation de compatibilité (`python -m pip install -r requirements.txt`) ; l’extra `dev` ajoute `httpx` pour les tests de l’API. `scikit-learn` est installé via `pyproject.toml` pour l’entraînement supervisé.

Installer un modèle Ollama, par exemple :

```powershell
ollama pull qwen2.5:7b
```

## Lancement

```powershell
streamlit run app/app.py
```

L’application présente une navigation latérale : Import, Vue d’ensemble, Qualité, Visualisations, Experts et Assistant.

Après l’import d’un CSV/XLSX, les compteurs de doublons, valeurs manquantes et valeurs aberrantes sont disponibles dans les vues Qualité/Vue d’ensemble. La page Visualisations propose automatiquement des graphiques adaptés aux types de colonnes. La page Assistant propose des questions pertinentes et accepte les questions saisies par l’utilisateur.

### Structure du dépôt

- `packages/biai_core/` — cœur modulaire sans interface : moteurs d’analyse, d’analytique, d’IA locale et de Machine Learning, contrats, réglages et adaptateurs locaux (artefacts sur disque, métadonnées SQLite avec migrations Alembic).
- `apps/api/` — API locale FastAPI (`biai_api`) du socle C, limitée aux endpoints de santé.
- `app/` — interface Streamlit transitoire : `app/app.py` et `app/views.py` importent directement `biai_core` ; les autres modules `app/*.py` restent des couches de compatibilité pour les imports et tests existants.

## API locale (socle C)

L’API locale du Lot 0 expose uniquement des endpoints de santé, sans authentification ni données.

```powershell
.\.venv\Scripts\python.exe -m biai_api
```

- Santé : `http://127.0.0.1:8000/api/v1/health`
- OpenAPI : `http://127.0.0.1:8000/openapi.json`

Variables d’environnement `BIAI_*` et valeurs par défaut :

| Variable | Valeur par défaut | Rôle |
|----------|-------------------|-------|
| `BIAI_DATA_DIR` | `~/.bi-agent-ai` (`%USERPROFILE%\.bi-agent-ai` sous Windows) | répertoire local des données et des artefacts (`<BIAI_DATA_DIR>/artifacts`) |
| `BIAI_DATABASE_URL` | non définie, dérivée en `sqlite:///<BIAI_DATA_DIR>/metadata.db` | URL SQLite des métadonnées ; toute URL non SQLite est refusée |
| `BIAI_API_HOST` | `127.0.0.1` | adresse d’écoute de l’API |
| `BIAI_API_PORT` | `8000` | port d’écoute de l’API |

> **Avertissement :** API de santé locale sans authentification ni données : ne pas l’exposer sur le réseau.

### Page Experts

La page Experts regroupe six experts locaux : Analyst (`data_analyst`), Data Scientist (`data_scientist`), Machine Learning (`machine_learning`), Qualité (`data_quality`), BI (`business_intelligence`) et Statistique (`statistics`). Chaque expert expose son périmètre, des exemples de questions et la liste fermée de ses outils autorisés.

- **Sélection directe ou routage** : choisissez un expert puis échangez dans son chat, ou saisissez une question dans le routeur pour qu’un expert autorisé soit proposé. Si Ollama est indisponible ou renvoie une réponse invalide, le routage bascule vers une sélection manuelle et le chat utilise un modèle local de secours sans prétendre qu’une explication IA a été produite.
- **Outils bornés** : Ollama peut choisir uniquement un outil autorisé pour l’expert ; les arguments sont validés localement (colonnes, limites, opérations) et aucun code arbitraire ou expression pandas n’est exécuté. Les lignes brutes du DataFrame ne sont jamais transmises à Ollama : seuls les métadonnées, agrégats et résultats d’outils le sont.
- **Machine Learning explicite** : en sélectionnant l’expert Machine Learning, l’utilisateur configure le formulaire (tâche classification ou régression, cible, features, part de test — 20 % par défaut —, modèle de base) puis doit cocher une confirmation avant tout entraînement. Le chat expert n’entraîne jamais de modèle automatiquement.
- **Workflow supervisé** : classification (régression logistique ou forêt aléatoire) et régression (régression linéaire ou forêt aléatoire), avec split reproductible (seed fixe `42`). Les seuils prudents imposent au moins 100 lignes et au moins 20 observations par classe en classification. Les métriques (accuracy, précision, rappel, F1 et matrice de confusion ; MAE, RMSE, R²) et les avertissements de fuite potentielle sont affichés avec la taille du split.
- **Prédiction et session** : une prédiction sur saisie est proposée après entraînement (les valeurs catégorielles sont choisies dans une liste et les nombres décimaux avec virgule sont acceptés). Le modèle reste uniquement en mémoire de session : aucune persistance permanente ni export n’est disponible, et il est réinitialisé au changement de fichier ou de données de travail.

Le chat utilise Ollama à `http://localhost:11434` avec `qwen2.5:7b` par défaut. Les chiffres sont produits par les outils pandas locaux ; Ollama sert à expliquer les résultats. Les réponses Ollama sont lues en streaming : une génération locale longue n’est pas coupée tant que le modèle continue d’émettre des jetons ; seul un service qui ne répond plus dans le délai imparti déclenche le repli. Si Ollama est indisponible ou ne répond pas dans le délai imparti, l’Assistant et les experts exécutent localement l’outil adapté et affichent le résultat sans prétendre qu’une explication IA a été produite.

## Tests

```powershell
python -m unittest discover -s tests -p "test*.py"
```

Variante verbeuse : `python -m unittest discover -s tests -p "test*.py" -v`.

## Confidentialité et limites

- Les fichiers sont traités localement par l’application.
- Aucun fournisseur IA externe n’est requis.
- Ollama est optionnel : le chat agentique, le chat expert et le routage utilisent Ollama pour l’explication et le choix d’outil ; en cas d’indisponibilité ou de délai dépassé, un fallback local explicite exécute les outils bornés et affiche les résultats, tandis que les analyses locales, les outils experts et le Machine Learning restent disponibles.
- L’agent et les experts sont limités à des outils d’analyse locaux autorisés ; ils ne peuvent pas exécuter du code arbitraire ou modifier les données automatiquement.
- Ollama ne reçoit jamais les lignes brutes du DataFrame ; seuls des métadonnées, agrégats, métriques et résultats bornés d’outils lui sont transmis pour les explications.
- Le Machine Learning se limite à la classification et à la régression supervisées de base (pas de clustering, pas de tuning/GridSearchCV).
- Les modèles entraînés restent en mémoire de session uniquement ; aucune persistance permanente ni export n’est proposé dans cette version.
- Les sessions sont temporaires et ne constituent pas une persistance des données à long terme.
