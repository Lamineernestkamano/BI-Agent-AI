# Studio web React — tranche locale (import, vue d’ensemble, qualité, assistant) — Design

Date : 2026-12-25

## Intent and why

L’utilisateur veut que BI-Agent-AI ressemble enfin à une véritable application, avec un design professionnel. Aujourd’hui, l’interface est encore Streamlit (`app/app.py`, `app/views.py`) avec un style minimal ; quand Ollama est indisponible, l’assistant affiche un dump JSON technique (`Résultat local : {...}`). Le design plateforme approuvé prévoit une interface React/TypeScript dédiée dans `apps/web`, Streamlit restant un client transitoire.

Le socle C est terminé : le cœur headless `biai_core` existe et l’API FastAPI locale (`apps/api/biai_api`) n’expose pour l’instant que `/api/v1/health`. Cette livraison crée la première tranche verticale du studio web, en mono-utilisateur local :

**import CSV/XLSX → vue d’ensemble → qualité des données → assistant avec réponses structurées**

Elle donne immédiatement un écran professionnel et corrige l’expérience de l’assistant sans attendre le Lot 1 complet (comptes, espaces, DuckDB/Parquet).

## Décisions actées avec l’utilisateur

- **Direction visuelle** : « Console sombre » (proposition B des maquettes) — fond bleu nuit, surfaces bleu ardoise, accents menthe et bleu, alertes ambre, typographie type Bahnschrift/Segoe UI, chiffres tabulaires.
- **Périmètre** : tranche verticale locale mono-utilisateur couvrant import, vue d’ensemble, qualité et assistant. Streamlit reste disponible pour Visualisations, Experts et ML en attendant les tranches suivantes.
- **Technologie** : interface React/TypeScript dans `apps/web`, branchée sur l’API FastAPI et le cœur `biai_core` existants.

## Goals

- Offrir une application web locale crédible et agréable : coquille applicative avec navigation latérale, sélecteur de jeu de données, états de chargement/vide/erreur soignés, responsive et accessible.
- Permettre d’importer un CSV ou XLSX, de retrouver ses imports après redémarrage de l’API, et d’en consulter la vue d’ensemble et le rapport de qualité.
- Permettre d’interroger l’assistant et d’afficher des réponses lisibles et structurées : résumé en français, blocs métriques, tableaux, barres, puces d’outils ; le repli local sans Ollama est clairement signalé et ne montre jamais de JSON brut.
- Exposer les fonctions correspondantes dans l’API FastAPI avec un contrat typé (OpenAPI), des erreurs normalisées et des tests.
- Conserver les 146 tests existants inchangés et verts, sans casser l’application Streamlit ni modifier la révision Alembic `0001_baseline`.
- Respecter les invariants de confidentialité : Ollama ne reçoit jamais de lignes brutes du DataFrame, aucun code arbitraire généré par le LLM n’est exécuté, aucun fournisseur externe n’est appelé.

## Non-goals

- Visualisations graphiques, Experts, Machine Learning et préparation/imputation dans l’interface React (couverts plus tard ; Streamlit reste utilisable).
- Comptes, authentification, organisations, espaces de travail, rôles, partage, audit, invitations.
- Versions immuables Parquet/DuckDB, connecteurs de bases, transformations, file de tâches asynchrone.
- Streaming des réponses de l’assistant, annulation en cours de génération, historique de chat persistant.
- Autres formats que CSV/XLSX, import multi-feuilles XLSX, ou modification/export des données.
- Fournisseurs IA externes, thème clair, installateur Windows, déploiement Docker.
- Retrait des écrans Streamlit : il n’aura lieu qu’après validation de la parité.

## Anti-goals

- Afficher du JSON brut, des traces techniques ou des identifiants internes dans l’interface.
- Faire croire qu’une explication IA a été produite pendant un repli local, ou inventer des chiffres.
- Envoyer des lignes brutes de DataFrame, des secrets ou des chemins locaux à Ollama ou à l’interface sous forme d’erreur technique.
- Exécuter du code Python/pandas arbitraire demandé par le LLM.
- Exposer l’API sur le réseau par défaut (elle reste sur `127.0.0.1`) ou charger des ressources externes (polices, CDN) à l’exécution.
- Ajouter des fonctionnalités produit à Streamlit ou modifier les tests existants pour faire passer la nouvelle version.

## Constraints

- **Existant à préserver** : 146 tests actuels inchangés et verts ; `tests/test_metadata_migrations.py` exige que la tête Alembic reste `0001_baseline` après `upgrade_database` ; `app/*` et les shims de compatibilité continuent de fonctionner.
- **Environnement** : Windows 10/11, Python ≥ 3.10 (`.venv` local), Node 26 / npm 11 disponibles ; fonctionnement hors ligne à l’exécution.
- **Stockage** : le slice utilise le stockage d’artefacts local existant (`LocalArtifactStore`, racine `<BIAI_DATA_DIR>/artifacts`) ; la base SQLite de métadonnées reste au socle `0001_baseline` et servira au Lot 1.
- **Confidentialité** : règle absolue, sans option de désactivation. Les résultats d’outils agrégés et bornés peuvent être transmis à Ollama : métadonnées, compteurs, scores, statistiques numériques, modalités catégorielles et clés d’agrégation. Les lignes brutes de DataFrame, les échantillons de valeurs brutes (aperçus, lignes dupliquées, valeurs aberrantes) et les indices de lignes ne sont jamais transmis au LLM.
- **Bornes** : fichier importé ≤ 200 Mo (limite existante `MAX_FILE_SIZE`) ; réponses d’assistant et tableaux bornés ; historique borné (comportement existant du cœur) ; question ≤ 2 000 caractères.
- **Accessibilité** : viser WCAG 2.2 AA (contrastes, focus visible, navigation clavier, libellés, `aria-live` pour les statuts/réponses, respect de `prefers-reduced-motion`, pas de couleur seule porteuse d’information).
- **Sécurité** : validation stricte des entrées API, identifiants de datasets opaques, aucun chemin fourni par l’utilisateur utilisé comme chemin d’artefact, erreurs génériques sans fuite, limitation de taille avant stockage, en-têtes de sécurité de base si le build est servi par FastAPI.

## Approaches

### Approche 1 — SPA React/Vite + API FastAPI typée (retenue)

`apps/web` est une SPA React + TypeScript construite avec Vite, avec un design system CSS maison. En développement, Vite sert l’interface et proxifie `/api` vers FastAPI ; le build de production peut être servi par FastAPI. L’API FastAPI est étendue avec des routes datasets et assistant qui s’appuient sur `biai_core` et le stockage d’artefacts local. L’assistant renvoie un contrat JSON structuré (mode, notice, texte, blocs typés) produit par un présentateur du cœur, testable indépendamment de l’interface.

- **Avantages** : aligné sur le design plateforme approuvé ; plafond de design élevé ; frontend et backend testables séparément ; contrat OpenAPI clair ; prépare les lots suivants.
- **Coûts** : outillage Node/Vite à maintenir, nouvelles routes API, présentation structurée à ajouter au cœur, migration douce des usages.

### Approche 2 — Pages FastAPI + HTMX/Alpine (écartée)

FastAPI rendrait des pages HTML avec des fragments HTMX.

- **Avantages** : moins d’outillage, pas de build Node, démarrage rapide.
- **Pourquoi écartée** : s’éloigne de la cible React/TypeScript approuvée ; les états riches du chat et la cohérence à long terme avec le studio BI sont moins bons ; le design system serait à reconstruire plus tard.

### Approche 3 — Tranche complète du Lot 1 (écartée)

Construire dès maintenant comptes, espaces, rôles, versions immuables Parquet/DuckDB, file de tâches et écrans React du Lot 1.

- **Avantages** : cible finale directement.
- **Pourquoi écartée** : trop long avant le premier écran professionnel ; l’utilisateur a explicitement choisi une tranche verticale locale.

## Architecture

```
apps/web/                       SPA React + TypeScript + Vite (nouveau)
  src/
    app/                        coquille, routes, providers
    components/                 design system et composants réutilisables
    features/                   import, overview, quality, assistant
    lib/                        client API, formatage, hooks
    styles/                     tokens « Console sombre », base, composants
  index.html, vite.config.ts, tsconfig.json, package.json, package-lock.json

apps/api/biai_api/
  main.py                       création de l'app, routes, service statique éventuel
  routes/health.py              inchangé
  routes/datasets.py            import, liste, détail, vue d'ensemble, qualité
  routes/assistant.py           question/réponse structurée
  errors.py                     enveloppe d'erreur normalisée et gestionnaires
  deps.py                       accès aux services (dataset library, Ollama)

packages/biai_core/biai_core/
  datasets/library.py           bibliothèque locale de datasets sur ArtifactStore
  ai/agent.py                   AgentResult enrichi (mode, notice, tool_result)
  ai/assistant_presentation.py  AgentResult -> réponse structurée (blocs)
  ai/agent_tools.py             formatage sûr déjà présent ; réutilisé
  settings.py                   éventuel réglage web_dist

docs/superpowers/specs/            ce document
```

Le cœur reste sans import FastAPI/Streamlit. Les routes API sont minces : validation/transport, délégation au cœur. L’interface ne calcule aucun chiffre métier : elle affiche les données fournies par l’API.

## Design system et direction visuelle (« Console sombre »)

- **Tokens principaux** : fond `#0B1220`, barre latérale `#0E1729`, surfaces `#111C30`, bordures `#1F2C44`/`#23324D`, texte principal `#E6EDF7`, texte secondaire `#9FB0C9`, accent menthe `#22D3A7`, accent bleu `#3B82F6`, avertissement ambre `#FBBF24`, erreur rouge lisible, succès menthe. Variables CSS dans `src/styles/tokens.css` pour permettre une évolution.
- **Typographie** : pile locale `Bahnschrift, "Segoe UI", system-ui, sans-serif` (aucune police distante) ; chiffres `font-variant-numeric: tabular-nums` pour les KPI et tableaux ; micro-libellés en majuscules espacées pour les titres de cartes.
- **Composants** : `AppShell` (barre latérale, barre supérieure, sélecteur de dataset, statut API), boutons, cartes, KPI, listes de barres, tableaux de données, badges/chips, bandeaux d’alerte, états vides, chargement (squelettes), erreurs, zone de dépôt de fichier, fil de chat et composeur, rendu de blocs de réponse.
- **Style** : dense mais aéré, bordures fines, rayons modérés, pas de dégradés génériques envahissants ; l’identité vient du bleu nuit + menthe + typographie. Pas de bibliothèque UI lourde ; icônes en SVG inline ou petite dépendance locale légère.
- **Thème** : sombre uniquement pour cette tranche (direction choisie) ; pas de bascule clair/sombre.

## Écrans et parcours

### Coquille applicative

- Barre latérale : marque « BI Agent AI », navigation **Import**, **Vue d’ensemble**, **Qualité**, **Assistant**, sélecteur du jeu de données courant, indicateur de connexion à l’API locale (`/api/v1/health`). Un pied de barre indique que Visualisations/Experts/ML restent dans Streamlit.
- Les écrans dépendant d’un dataset sont désactivés ou invitent à importer un fichier s’il n’y en a aucun. Les écrans sans dataset affichent un état vide avec bouton d’import.
- Sur petit écran, la barre latérale devient un tiroir accessible via un bouton menu ; le contenu passe en une colonne ; les tableaux défilent dans leur carte sans provoquer de débordement horizontal de la page.
- Route par défaut : dernier dataset sélectionné (mémorisé localement) sinon Import ; après import, navigation vers la Vue d’ensemble du dataset créé.

### 1. Import

- Zone de dépôt (glisser-déposer + sélection de fichier) acceptant `.csv` et `.xlsx`, avec libellé accessible et indication de la limite de 200 Mo.
- Pendant l’envoi : état désactivé + indicateur de progression/chargement. En cas d’erreur API : message clair en français (format non supporté, fichier trop volumineux, fichier illisible, API injoignable) sans détail technique.
- Liste des imports locaux récents (nom, format, lignes, colonnes, date) avec action pour ouvrir chaque dataset ; état vide pédagogique au premier lancement.
- L’import stocke le fichier source et ses métadonnées localement pour être rouvert après redémarrage de l’API.

### 2. Vue d’ensemble

- En-tête : nom du fichier, badge de format, date d’import.
- Cartes KPI : lignes, colonnes, cellules manquantes, lignes dupliquées, score qualité (avec lien vers Qualité).
- « Valeurs manquantes par colonne » : barres horizontales triées par nombre décroissant, avec compteur et pourcentage lisibles (top colonnes, le reste accessible dans Qualité).
- Profil des colonnes : tableau (nom, type, manquants, % manquants, valeurs distinctes), éventuellement statistiques numériques synthétiques.
- État vide/erreur propre si le dataset est introuvable ou l’API indisponible.

### 3. Qualité

- Score global et décomposition complétude/unicité (jauges ou barres + chiffres).
- Sections avec titres, compteurs et états vides explicites :
  - valeurs manquantes par colonne (tableau trié) ;
  - lignes dupliquées : compteur + aperçu tabulaire borné des lignes dupliquées ;
  - valeurs aberrantes (IQR) par colonne numérique : compteur, bornes, échantillon borné ;
  - valeurs invalides (négatives) par colonne ;
  - colonnes inutiles (vides ou constantes) avec raison ;
  - colonnes numériques stockées en texte avec échantillon et recommandation.
- Lecture seule : aucune modification de données dans cette tranche.

### 4. Assistant

- Fil de conversation : messages utilisateur et réponses assistant ; historique envoyé à l’API limité aux derniers échanges de la session en cours ; changement de dataset = nouveau fil.
- Questions suggérées issues de l’API (`recommend_questions`) affichées comme puces cliquables ; zone de saisie (Entrée envoie, Maj+Entrée retour à la ligne), désactivée pendant le chargement ; indicateur d’analyse en cours (l’appel Ollama peut être lent).
- Rendu d’une réponse assistant :
  - si **repli local** : bandeau ambre explicite avec la raison (Ollama indisponible / délai dépassé / modèle configuré introuvable), badge « Repli local », texte de synthèse calculé localement ;
  - si **Ollama** : texte d’explication du modèle, clairement distinct des chiffres calculés ;
  - dans tous les cas : blocs structurés (métriques, barres, tableaux) issus des résultats d’outils, puces « Outils utilisés » avec libellés français.
- **Aucun JSON brut** n’est affiché, ni dans le texte, ni dans un bloc. Les erreurs API (question vide, échec modèle, dataset absent) s’affichent comme message d’erreur lisible avec possibilité de réessayer ; la question saisie n’est pas perdue.
- Les lignes d’aperçu ou doublons sont rendues dans l’interface pour l’utilisateur ; elles ne sont jamais incluses dans les messages envoyés à Ollama.

## API locale

Toutes les nouvelles routes sont sous `/api/v1`, en JSON UTF-8, avec enveloppe `{"data": ...}` pour les succès et `{"error": {"code", "message", "details?"}}` pour les erreurs. La route `/api/v1/health` reste strictement inchangée.

| Méthode | Route | Rôle |
|---|---|---|
| `GET` | `/api/v1/health` | Existant : vérifie métadonnées et artefacts |
| `POST` | `/api/v1/datasets?filename=<encodé>` | Importe un CSV/XLSX (corps = octets bruts, `application/octet-stream`), retourne `201` + `Location` |
| `GET` | `/api/v1/datasets` | Liste les datasets locaux, du plus récent au plus ancien |
| `GET` | `/api/v1/datasets/{dataset_id}` | Résumé d’un dataset |
| `GET` | `/api/v1/datasets/{dataset_id}/overview` | Vue d’ensemble (KPI, manquants, profil colonnes, questions suggérées) |
| `GET` | `/api/v1/datasets/{dataset_id}/quality` | Rapport de qualité complet borné |
| `POST` | `/api/v1/datasets/{dataset_id}/assistant` | Question à l’assistant, réponse structurée |

### Import sans dépendance multipart

L’upload se fait en corps binaire brut avec `filename` en paramètre de requête (encodé URL, UTF-8), ce qui évite d’ajouter `python-multipart` et garde les octets exacts. Le nom est validé : pas de séparateur de chemin, extension `.csv` ou `.xlsx` uniquement. L’API vérifie la taille (pré-contrôle `Content-Length` + lecture bornée à `MAX_FILE_SIZE`), lit les octets, les valide via `biai_core.datasets.analyzer.load_dataset` sur un tampon mémoire portant `.name`/`.size` (même logique d’encodage/détection de séparateur que l’existant), puis persiste le fichier et son manifeste si l’analyse réussit.

- `201` : `{"data": DatasetSummary}` + `Location`.
- `400` nom de fichier invalide ou fichier illisible ; `413` trop volumineux ; `415` format non supporté ; `422` corps vide/invalide.
- Aucun message d’erreur ne contient de chemin absolu, de pile d’appels ou de détail interne. Les exceptions de parsing inattendues deviennent un message générique côté client (détail journalisé côté serveur si utile).

### Modèles principaux

`DatasetSummary` :
```json
{
  "id": "0123456789abcdef0123456789abcdef",
  "filename": "logements.csv",
  "format": "csv",
  "size_bytes": 123456,
  "row_count": 1200,
  "column_count": 12,
  "created_at": "2026-12-25T10:30:00Z"
}
```

`Overview` (`data`) :
```json
{
  "dataset": { "...": "DatasetSummary" },
  "kpis": {
    "rows": 1200,
    "columns": 12,
    "missing_cells": 2713,
    "duplicate_rows": 0,
    "quality_score": 82.5
  },
  "missing_by_column": [
    {"column": "etage", "missing_count": 990, "missing_percentage": 82.5}
  ],
  "columns": [
    {
      "name": "etage",
      "type": "float64",
      "missing_count": 990,
      "missing_percentage": 82.5,
      "unique_count": 6
    }
  ],
  "numeric_statistics": [
    {"column": "surface_m2", "count": 295, "mean": 45.2, "std": 12.1, "min": 12.0, "median": 44.0, "max": 98.0}
  ],
  "recommended_questions": ["Quelles colonnes contiennent le plus de valeurs manquantes ?"]
}
```
Les noms exacts des statistiques numériques et détails d’affichage peuvent être ajustés par le constructeur tant que le frontend et l’OpenAPI restent cohérents ; les clés de KPI, `missing_by_column`, `columns` et `recommended_questions` ci-dessus sont le contrat minimal.

`Quality` (`data`) :
- `score` : `overall_score`, `completeness_score`, `uniqueness_score`, `missing_cells`, `duplicate_rows` ;
- `missing_by_column` (trié décroissant) ;
- `duplicates` : `duplicate_count`, `duplicate_groups`, `preview_rows` (≤ 20 lignes, valeurs JSON sûres), `preview_truncated` ;
- `outliers` : par colonne numérique `column`, `outlier_count`, `q1`, `q3`, `iqr`, `lower_limit`, `upper_limit`, `sample_values` (≤ 20), `sample_truncated` ;
- `invalid_values` : par colonne numérique `column`, `invalid_count`, `invalid_values` (≤ 20) ;
- `useless_columns` : `column`, `reason` ;
- `numeric_text_columns` : `column`, `detected_count`, `sample_values` (≤ 5), `recommendation`.

`AssistantRequest` :
```json
{
  "question": "Quelles colonnes contiennent le plus de valeurs manquantes ?",
  "history": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ]
}
```
`history` optionnel (défaut `[]`), borné par le cœur ; `question` non vide après trim, ≤ 2 000 caractères ; validation `422` sinon.

`AssistantResponse` (`data`) :
```json
{
  "mode": "local",
  "notice": "Ollama est indisponible : analyse locale de secours.",
  "answer": "Les colonnes les plus incomplètes sont etage (990), surface_m2 (905), acces_eau (480), nb_salles_de_bain (209), distance_kaloum_m (129).",
  "blocks": [
    {
      "type": "bars",
      "title": "Valeurs manquantes par colonne",
      "items": [
        {"label": "etage", "value": 990, "display": "990", "share": 1.0}
      ]
    }
  ],
  "tools": [
    {"name": "missing_values", "label": "Valeurs manquantes", "arguments": {}}
  ]
}
```

- `mode` : `"ollama"` (explication ou réponse directe du modèle) ou `"local"` (repli explicite ; `notice` non nul). Le repli local couvre l’indisponibilité d’Ollama, le délai dépassé et le modèle configuré introuvable (`OllamaModelNotFoundError`), ce dernier produisant une notice explicite mentionnant le modèle manquant.
- `blocks` : union discriminée par `type` :
  - `metrics` : `title?`, `items: [{label, value, hint?}]` (valeurs formatées en chaînes) ;
  - `bars` : `title`, `items: [{label, value: number, display: string, share: number}]` (`share` entre 0 et 1 par rapport au maximum, pour la largeur de barre) ;
  - `table` : `title?`, `columns: [{key, label}]`, `rows: [{...}]` (cellules JSON sûres, bornées), `truncated?`, `caption?`.
- `tools` : outils effectivement exécutés, avec libellé français ; `[]` si réponse directe sans outil.

### Correspondance outil → blocs

| Outil | Présentation |
|---|---|
| `dataset_summary` | `metrics` (lignes, colonnes, doublons) |
| `column_types` | `table` colonne/type |
| `missing_values` | `bars` triées décroissant + texte de synthèse citant les colonnes |
| `duplicates` | `metrics` compteur + `table` aperçu borné |
| `outliers` | `table` par colonne (compteur, bornes, échantillon borné) |
| `numeric_statistics` | `metrics`/`table` des statistiques par colonne |
| `categorical_summary` | `bars` des catégories (modalités nulles affichées « Non renseigné ») + `metrics` utiles |
| `preview` | `table` bornée des lignes (affichage utilisateur uniquement ; jamais envoyée au LLM) |

Tout résultat non mappé est présenté de façon structurée (tableau/métriques sûrs) ou omis ; jamais sérialisé en JSON brut dans `answer`.

### Erreurs normalisées

- `404` `dataset_not_found` : dataset inconnu ou supprimé.
- `422` `validation_error` : requête invalide (y compris erreurs de validation FastAPI, reformatées dans l’enveloppe).
- `502` `assistant_error` : échec contrôlé de l’agent (réponse Ollama invalide, outil refusé) ; message français contrôlé, pas de détail technique brut. Un modèle Ollama introuvable n’est pas un `502` : il déclenche le repli local explicite décrit ci-dessus.
- `500` `internal_error` : message générique unique, jamais de trace ni de chemin ; détail journalisé côté serveur.
- `503` : réservé à `/api/v1/health` (contrat existant inchangé).

## Cœur (`biai_core`)

### Bibliothèque locale de datasets (`datasets/library.py`)

Nouveau service headless `DatasetLibrary` (nom ajustable) construit sur le protocole `ArtifactStore` existant et l’espace de travail `"local"` :

- **Stockage** : clé source `datasets/{id}/source.csv` ou `.xlsx`, manifeste `datasets/{id}/manifest.json`, index `datasets/index.json`. L’identifiant est un UUID hexadécimal (aucun nom de fichier ou entrée utilisateur dans un chemin d’artefact) ; le nom original n’est conservé que comme métadonnée d’affichage.
- **Opérations** : enregistrer un upload (valider via `load_dataset`, générer le résumé), lister (index trié récent → ancien), obtenir un résumé, charger le DataFrame, calculer la vue d’ensemble et le rapport de qualité via les fonctions existantes de `biai_core.datasets.analyzer` et `biai_core.analytics.question_recommender`.
- **Persistance** : après redémarrage, une nouvelle instance relit l’index et les manifestes depuis les artefacts ; les sources restent disponibles. Cache mémoire borné facultatif pour DataFrames/rapports, sans modifier les artefacts.
- **Alembic** : aucune nouvelle migration ; la tête reste `0001_baseline` pour respecter les tests existants.
- **Bornage** : tous les tableaux/échantillons renvoyés sont bornés et passés par une sérialisation JSON sûre (réutiliser `json_safe`).
- **Concurrence** : verrou en processus pour les écritures d’index (mono-utilisateur local) ; pas de dépendance à une base externe.

### Agent et présentation structurée

- `AgentResult` gagne des champs optionnels rétrocompatibles : `mode` (`"ollama"`/`"local"`/vide), `notice`, `tool_result` (résultat JSON sûr de l’outil exécuté, ou `None`). Les champs `answer`, `tool_calls`, `error` existants et leur contenu (y compris les réponses de repli de Streamlit) restent inchangés pour ne casser aucun test ni l’interface actuelle.
- Nouveau module `ai/assistant_presentation.py` : fonction pure qui transforme `AgentResult` en réponse structurée de l’API :
  - mode `local` : `notice` = raison exacte (indisponible/délai), `answer` reconstruite proprement à partir de `tool_result` (ex. liste des colonnes manquantes avec compteurs), blocs générés depuis `tool_result` ; jamais le texte JSON brut de `AgentResult.answer` ;
  - mode `ollama` : `answer` = explication du modèle ; blocs générés localement depuis `tool_result` ;
  - sans outil : blocs vides, texte adapté (repli local explicite ou réponse directe Ollama).
- **Durcissement confidentialité (tous les appelants du formateur)** : `format_explanation_payload` est partagé par l’assistant et les experts ; le durcissement s’y applique donc pour tous les prompts Ollama, y compris Streamlit Experts. Avant envoi au LLM, sont retirés : les lignes de `preview` (colonnes + nombre de lignes seulement), les lignes de `duplicates` (compteur seulement, pas de lignes), les échantillons/valeurs et indices de lignes de `outliers` (compteurs/bornes agrégés seulement ; le résumé d’affichage local peut garder les échantillons), et les indices de lignes de `filter_rows` (compteur seulement). Restent autorisés car agrégés/bornés : compteurs, bornes, statistiques numériques, modalités catégorielles et clés d’agrégation. Les tests existants restent compatibles (ils vérifient le comptage et les colonnes, pas les valeurs dans le prompt). Le repli local destiné à l’affichage utilisateur conserve son comportement actuel dans Streamlit.
- **Modèle Ollama introuvable** : `DataAnalysisAgent` intercepte `OllamaModelNotFoundError` et produit le même repli local explicite que pour une indisponibilité ou un délai dépassé, avec une notice dédiée mentionnant le modèle configuré introuvable ; l’API renvoie `mode="local"` et le bandeau ambre affiche cette raison.
- L’API injecte le client Ollama via une fabrique/`app.state` (par défaut `OllamaClient()` lisant `OLLAMA_URL`/`OLLAMA_MODEL`), remplaçable par un faux client dans les tests sans requête réseau.

## Stockage et lancement

- **Dev** : lancer l’API (`python -m biai_api`) sur `127.0.0.1:8000` puis `npm run dev` dans `apps/web` ; Vite sert sur `127.0.0.1:5173` et proxifie `/api` vers l’API. Pas de CORS permissif nécessaire.
- **Build local** : `npm run build` produit `apps/web/dist`. FastAPI peut servir ce build (fichiers statiques + repli SPA sur les routes client) après les routes `/api/v1` quand le répertoire existe ou est configuré (`BIAI_WEB_DIST`), permettant d’ouvrir l’application sur `http://127.0.0.1:8000/`. Les chemins `/api/*`, `/openapi.json` et `/docs` ne sont jamais interceptés par le repli SPA ; les routes API inconnues restent des 404 JSON.
- `.gitignore` couvre `apps/web/node_modules/` et `apps/web/dist/` ; `package-lock.json` est commité.
- `README.md` documente le lancement, l’installation Node, les routes API et le fait que Streamlit reste disponible pour les écrans hors périmètre ; les commandes de test existantes restent valables.

## Confidentialité, sécurité, accessibilité

- Aucune ligne/valeur brute de DataFrame dans les prompts Ollama ; aucun envoi réseau autre que l’appel Ollama local (ou l’API locale).
- Aucun code arbitraire généré par le LLM ; seuls les outils bornés existants sont exécutés.
- Identifiants de datasets validés (UUID hexadécimal), fichiers stockés sous des clés fixes, rejet des noms avec séparateurs de chemin, limite de taille avant lecture complète, erreurs sans chemins ni traces.
- Interface : contrastes AA sur les tokens, focus visible, navigation clavier complète, libellés de formulaire, `role="alert"`/`aria-live` pour erreurs et nouvelles réponses, tableaux avec en-têtes, information jamais portée par la couleur seule, `prefers-reduced-motion`.
- Aucune ressource CDN/police distante ; tout fonctionne hors ligne.

## Tests et vérification

TDD obligatoire, tests existants inchangés.

- **Cœur** : tests de `DatasetLibrary` (upload + relecture après nouvelle instance, validation format/taille/nom, identifiants inconnus, calcul overview/quality, sérialisation bornée), tests de `assistant_presentation` pour chaque outil et les modes local/Ollama/sans outil, tests de confidentialité prouvant que les prompts envoyés à un faux Ollama (assistant et experts) ne contiennent pas de valeurs sentinelles de lignes brutes, d’échantillons ou d’indices de lignes (preview, duplicates, outliers, filter_rows), test du repli local sur modèle Ollama introuvable, et compatibilité des réponses locales existantes.
- **API** : tests `TestClient` pour l’import (CSV/XLSX, succès, 400/413/415/422), liste/détail/overview/quality, dataset inconnu (404), assistant avec faux Ollama (mode Ollama, modèle introuvable, repli local), absence de JSON brut dans la réponse local, erreurs normalisées sans fuite de chemins, éventuel service du build statique si implémenté. Les tests santé existants passent sans modification.
- **Frontend** : Vitest + React Testing Library (jsdom) pour le client API (succès/erreurs/enveloppe), l’import (upload, erreurs, liste), la vue d’ensemble (KPI, barres, tableaux), la qualité (sections et états vides), l’assistant (envoi, questions suggérées, rendu des blocs, bandeau de repli local, absence de JSON brut, erreur/réessai), la coquille et la navigation. Cible de couverture ≥ 80 % sur le code testé ; `npm run build` et vérification TypeScript strict doivent passer.
- **Vérification de bout en bout** : lancer l’API et le web localement, importer un CSV de démonstration, parcourir Vue d’ensemble, Qualité et Assistant (dont une question sur les valeurs manquantes sans Ollama pour vérifier le bandeau local et les barres), consigner les résultats dans le rapport de vérification. Un test Playwright pourra être ajouté sans changer le contrat ; il n’est pas requis pour cette tranche si l’outillage navigateur local n’est pas disponible.
- Commande de non-régression : `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test*.py"` doit rester verte sans bruit nouveau (hors avertissement de dépréciation tiers déjà connu).

## What’s left to the builder

- Versions exactes et dépendances npm (React, Vite, React Router ou routage équivalent, Vitest, Testing Library, jsdom), à verrouiller dans `package-lock.json` ; éviter les bibliothèques lourdes.
- Découpage fin des composants, organisation CSS (fichiers de tokens + styles de composants/CSS modules), jeu d’icônes inline ou petite dépendance locale.
- Détails de mise en page et de micro-interactions dans le respect de la direction « Console sombre » et de l’accessibilité AA.
- Conventions de nommage internes, formatage des dates et des nombres en français, textes exacts des messages (clairs et sans jargon).
- Stratégie de cache mémoire et verrouillage fin de `DatasetLibrary`, ainsi que l’emplacement exact du service statique SPA dans `create_app`.
- Bornes précises des tableaux/blocs dans les limites indiquées, et éventuel test Playwright de fumée.
- Découpage en tâches du plan d’implémentation (cœur → API → frontend → documentation/vérification) dans le respect du TDD.
