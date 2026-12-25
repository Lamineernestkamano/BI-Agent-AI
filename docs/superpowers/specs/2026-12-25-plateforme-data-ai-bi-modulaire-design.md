# BI-Agent-AI — Plateforme modulaire data, BI et IA — Design

## Intent and why

BI-Agent-AI doit devenir une plateforme unique réunissant les compétences d’un expert data science/IA et d’un expert Power BI, pour des utilisateurs de données, des entreprises et des particuliers.

L’application actuelle (Streamlit, import CSV/XLSX, diagnostics de qualité, visualisations, six experts, ML supervisé de base, Ollama local) couvre l’analyse locale exploratoire. Il lui manque les briques structurantes d’une plateforme : préparation versionnée, modèle sémantique et dashboards partageables, ML/statistiques avancés, séries temporelles, NLP/RAG, gouvernance, comptes et collaboration. Le but est de combler ces manques sans perdre les acquis : moteurs déterministes pour les chiffres, Ollama local, prudence sur la vie privée et refus de l’exécution de code arbitraire par le modèle.

Trois cibles de déploiement sont construites dans cet ordre :

1. **C — socle local-first modulaire** : les moteurs (données, BI, ML, IA, gouvernance) deviennent des briques indépendantes de l’interface, avec stockage et fournisseur IA interchangeables. L’application Streamlit reste utilisable pendant la transition.
2. **B — plateforme web multi-utilisateurs self-hosted** : API, comptes, espaces de travail, rôles, partage, dashboards, modèle sémantique et tâches de fond. Le même code tourne en local mono-utilisateur ou en serveur privé.
3. **A — application Windows locale tout-en-un** : même socle et même interface, installateur unique avec stockage embarqué et Ollama, sans Docker.

## Décisions produit actées

- **Ordre** : B et C d’abord, puis A. B n’est pas un SaaS public au départ : déploiement self-hosted privé, sans inscription publique ni facturation ; le modèle de données prévoit plusieurs organisations/espaces pour ne pas bloquer une évolution ultérieure.
- **Voie de construction retenue** : socle modulaire headless + API FastAPI + interface web React dédiée + PostgreSQL (métadonnées serveur) + DuckDB/Parquet (analytique) + worker asynchrone. Streamlit reste un client transitoire branché sur le même socle.
- **IA** : Ollama local par défaut. Des fournisseurs externes compatibles OpenAI sont optionnels, désactivés par défaut, activés par un administrateur avec consentement explicite par espace de travail.
- **Connecteurs** : lecture seule initialement ; aucune écriture ni retour vers les systèmes sources.
- **Périmètre BI** : sous-ensemble DAX-compatible documenté et moteur de mesures avec vrai contexte de filtre ; pas d’import/export PBIX ni promesse de compatibilité Power BI complète.

## Goals

- **Socle C** : paquets Python sans interface, contrats stables, exécution identique en local et en serveur, migration progressive des fonctions existantes sans régression.
- **Données** : import CSV/XLSX/Parquet/JSON et bases relationnelles en lecture seule ; versions de jeux de données immuables ; préparation par étapes typées ; règles de qualité ; lignée des données.
- **BI** : modèle sémantique (tables, relations, hiérarchies, colonne de dates, mesures, colonnes calculées), sécurité au niveau des lignes, tableaux de bord multi-pages, visuels essentiels, filtres, filtres croisés, exploration hiérarchique, drill-through, actualisation, partage et export.
- **Data science / ML** : EDA outillée, feature engineering, supervisé, non supervisé, validation croisée et réglage d’hyperparamètres, explicabilité, séries temporelles et prévision, détection d’anomalies, expériences et registre de modèles, scoring par lot et à la ligne, AutoML borné.
- **NLP et IA** : collections documentaires avec réponses citées (RAG), classification/sujets de texte, assistants à outils typés, brouillons de visuels/mesures/SQL en langage naturel, agents bornés avec approbations.
- **Multi-utilisateurs B** : comptes locaux et OIDC, organisations/espaces de travail, rôles, partage, secrets chiffrés, journal d’audit, tâches en arrière-plan, sauvegardes, déploiement Docker Compose.
- **Local A** : installateur Windows réutilisant le même cœur, la même API et la même interface web, avec stockage local et Ollama ; serveur lié à `127.0.0.1` uniquement.
- **Continuité** : les fonctionnalités actuelles (import → diagnostics → questions → experts → graphiques → ML de base) restent disponibles tout au long de la migration.

## Non-goals

- SaaS public multi-tenant, facturation, abonnements, portails clients.
- Import/export PBIX, compatibilité DAX complète, parité visuelle avec tous les visuels Power BI.
- Ingestion temps réel (streaming), entrepôt distribué, calcul big data.
- Requêtes directes (DirectQuery, fédération) sur les bases externes : les sources relationnelles sont importées par instantané versionné.
- Écriture vers les bases sources, connecteurs SaaS exhaustifs dans les premières livraisons.
- Partages publics ou anonymes par lien, envoi d’e-mails (SMTP) en V1 : les invitations utilisent un lien copiable et les notifications restent dans l’application.
- OCR des documents scannés, extraction avancée de tableaux et ingestion d’URL pour le RAG.
- Exécution de code arbitraire généré par le LLM, notebooks Python non isolés ; le bac à sable de code, le deep learning/GPU et la vision sont des lots ultérieurs optionnels.
- Applications mobiles natives, multi-région active-active.
- Publication automatique de contenu produit par l’IA.
- Stockage de secrets en clair, envoi de lignes brutes de DataFrame ou de secrets à un fournisseur (local ou externe).

## Anti-goals

- Laisser croire à une compatibilité Power BI complète ou à des agents autonomes non bornés.
- Présenter des chiffres, métriques ou requêtes inventés par le LLM comme des faits calculés.
- Modifier silencieusement des données ou publier un dashboard/modèle sans confirmation humaine.
- Mélanger les données entre espaces de travail (requêtes, cache, embeddings, RAG).
- Exposer les identifiants de connexion dans l’API, les logs ou les prompts.
- Exposer le serveur local sur le réseau par défaut.
- Présenter un modèle comme prêt pour la production sans procédure d’évaluation, version de données et limites.

## Constraints

- **Matériel de référence** : CPU seul (Intel i7-8665U 4 cœurs/8 threads, 15,8 Go RAM), `qwen2.5:7b` via Ollama (~2 tokens/s en génération). L’interface ne doit jamais bloquer sur un calcul ou une génération : tâches longues asynchrones, streaming, timeouts, annulation, sorties bornées.
- **Enveloppe de charge initiale** : sur la machine de référence, une version de dataset jusqu’à 1 Go / 5 millions de lignes (cas courant < 100 Mo) ; une collection documentaire jusqu’à 200 documents ou 2 000 pages (~200 Mo) ; en mode B jusqu’à 20 utilisateurs actifs et 2 tâches lourdes simultanées. Profilage et préparation doivent tenir dans 16 Go (DuckDB, colonnes sélectionnées, échantillons pour pandas). Ces limites sont configurables et les preuves de performance sont établies sur cette enveloppe.
- **Existant** : Python, pandas, scikit-learn, Plotly, Streamlit, Ollama local. Les 121 tests et l’application Streamlit restent valides pendant la migration ; la logique déterministe est extraite avec des tests équivalents, pas réécrite avec un comportement différent.
- **Confidentialité** : règle absolue, sans option de désactivation : Ollama ne reçoit jamais de lignes brutes du DataFrame, seulement métadonnées, agrégats, métriques, extraits documentaires indexés nécessaires au RAG et contexte textuel borné. Un fournisseur externe, désactivé par défaut, ne reçoit qu’un contexte borné après consentement explicite de l’espace de travail, jamais de lignes brutes ni de secrets.
- **Sécurité** : aucun code Python ou expression pandas arbitraire fourni par le LLM ; outils typés et validés ; requêtes paramétrées ; secrets chiffrés au repos ; cookies de session `HttpOnly`, `Secure`, `SameSite=Lax` ; protection CSRF ; limitation de débit sur l’authentification.
- **Déploiement** : le mode serveur tourne via Docker Compose (API, worker, PostgreSQL, Redis, Ollama optionnel) ; le mode local ne requiert ni Docker, ni PostgreSQL, ni Redis. La nouvelle interface vise WCAG 2.2 AA.
- **Stockage** : Parquet + DuckDB pour l’analytique ; métadonnées via SQLAlchemy/Alembic (SQLite en local, PostgreSQL en serveur) ; pas de dépendance obligatoire à un cloud.

## Approaches

### Approche 1 — Rester en Streamlit et extraire les moteurs

Ajouter base de données, authentification et multi-utilisateurs autour de Streamlit. Rapide et réutilise l’existant, mais l’édition de dashboards type Power BI (grille, filtres croisés, drill-down), l’API publique, la concurrence et le packaging local sont limités.

### Approche 2 — Socle headless + API FastAPI + interface web React (retenue)

Le cœur métier devient un paquet Python sans interface. FastAPI expose les services, un worker exécute les tâches longues, React fournit le studio BI et l’espace de travail, Streamlit reste un client transitoire. PostgreSQL porte comptes, espaces, métadonnées et audit ; DuckDB/Parquet porte l’analytique.

Trade-offs : travail initial plus important (deux surfaces UI, API, migrations), mais c’est la seule voie qui couvre réellement BI + data science/IA et qui sert B puis A avec le même socle et la même interface. C’est l’approche retenue.

### Approche 3 — Assembler un BI open source (Superset/Metabase) + workbench DS/IA séparé

Dashboards, connecteurs et rôles obtenus vite, mais deux expériences distinctes, deux systèmes de droits à synchroniser, IA peu intégrée, modèle sémantique loin de Power BI et packaging local lourd. Conservée comme plan de secours si la priorité absolue devenait « dashboards prêts vite ».

## Architecture

```
packages/biai_core/        domaine pur : aucun import FastAPI/Streamlit/React
  datasets/ prep/ quality/ analytics/
  bi/ ml/ timeseries/ nlp/ ai/ governance/
apps/api/                  FastAPI : REST /api/v1, sessions, OpenAPI
apps/worker/               tâches asynchrones (import, refresh, entraînement, indexation, export)
apps/web/                  React + TypeScript
apps/desktop/              packaging Windows A (lot tardif)
app/                       Streamlit actuel, client transitoire
docs/superpowers/specs/    conceptions
```

### Cœur métier (`biai_core`)

- **datasets** : ingestion de fichiers (CSV, XLSX, Parquet, JSON/JSONL) et de bases relationnelles en lecture seule par instantané, détection d’encodage/séparateur/feuilles, inférence de schéma avec confirmation utilisateur, versions immuables en Parquet, profilage.
- **prep** : graphe d’étapes déclaratives (sélection, renommage, typage, filtre, déduplication, imputation, dérivation par expressions sûres, jointure, union, agrégation, pivot). Chaque exécution crée une nouvelle version avec lignée. Les calculs de l’analyseur actuel (doublons, manquants, aberrants IQR, colonnes inutiles, score qualité) sont portés dans le cœur.
- **qualité** : règles (non nul, unique, plage, regex, référence) et rapports d’exécution.
- **analytics** : moteur de requête DuckDB, filtres, agrégations, limites de lignes, timeouts. Les bases relationnelles (PostgreSQL, MySQL, SQLite, SQL Server pour la première livraison) sont lues en lecture seule puis copiées en instantanés Parquet lors de l’import ou de l’actualisation : mode import uniquement, pas de DirectQuery ni de fédération. Les brouillons SQL générés par l’IA s’exécutent sur le moteur DuckDB du modèle, jamais sur la base source.
- **bi** : modèle sémantique, relations/cardinalité/sens du filtre, hiérarchies, table de dates marquée, mesures compilées avec contexte de filtre, sécurité au niveau des lignes (RLS), spécifications de dashboards et de visuels, compilation en SQL. Mesures : sous-ensemble DAX-compatible documenté (agrégations, arithmétique, `DIVIDE`, `CALCULATE`/`FILTER` de base, intelligence temporelle sur table de dates marquée) et échappatoire SQL pour les cas avancés ; toute syntaxe non supportée est rejetée explicitement, jamais approximée.
- **ml** : pipelines de features, supervisé, non supervisé, validation croisée, recherche bornée d’hyperparamètres, métriques, explicabilité, registre d’expériences/modèles, scoring. Règles de prudence conservées : procédure visible, seed reproductible, seuils minimaux (≥ 100 lignes, ≥ 20 observations par classe en classification), avertissements de fuite de données.
- **timeseries** : rééchantillonnage, décomposition, baselines, lissage exponentiel, ARIMA/SARIMAX, modèles à lags, backtest glissant, intervalles de prévision quand disponibles, détection d’anomalies.
- **nlp** : nettoyage, TF-IDF, embeddings, classification de texte, sujets, extraction de mots-clés, recherche sémantique. Formats de documents RAG en V1 : PDF avec texte natif, DOCX, TXT/Markdown, HTML, CSV/XLSX comme documents. Les PDF scannés sans texte extractible sont signalés comme non supportés ; OCR, extraction avancée de tableaux et ingestion d’URL sont hors périmètre initial.
- **ai** : fournisseurs LLM/embeddings, orchestrateur à outils typés, garde-fous, budgets, fallbacks, prompts versionnés. Les six experts deviennent des profils outillés du cœur, pas des agents indépendants.
- **governance** : politiques de sortie, audit, hooks de permissions, traçabilité.

### Stockage et adaptateurs

| Préoccupation | Local (C/A) | Serveur (B) |
|---|---|---|
| Métadonnées | SQLite | PostgreSQL 16 |
| Analytique | Parquet + DuckDB | Parquet + DuckDB (volume partagé) |
| File de tâches | en processus | Redis + worker |
| Vecteurs | LanceDB | pgvector |
| Secrets | clé locale | coffre applicatif chiffré (clé d’environnement) |

Les adaptateurs sont derrière des interfaces du cœur. Les migrations Alembic couvrent les deux modes. Chaque objet métier porte un `workspace_id` ; l’isolation est vérifiée au niveau service, requête, cache et index vectoriel.

### API, tâches et collaboration

- API REST versionnée `/api/v1` : organisations, espaces, membres, datasets et versions, transformations, modèles sémantiques, mesures, dashboards, collections documentaires, expériences/modèles, conversations, partages, audit. Pagination par curseur, erreurs normalisées, OpenAPI généré.
- Sessions UI par cookie `HttpOnly`/`Secure`/`SameSite=Lax` avec CSRF ; jetons d’API personnels pour l’automatisation.
- Tâches persistées (import, actualisation, entraînement, indexation, export) avec statut, progression, annulation, journaux ; sorties et fichiers produit dans l’espace de travail.
- Verrouillage optimiste et brouillons/publications pour dashboards, modèles et transformations.
- Rôles d’espace de travail : propriétaire, administrateur, éditeur, lecteur. Un rôle lecteur ou éditeur peut être accordé sur une ressource précise à un membre de l’espace. Un administrateur d’instance ne lit pas les données d’un espace dont il n’est pas membre. Il n’y a ni partage anonyme ni lien public en V1.
- **Attributs RLS** : paires clé/valeur portées par l’adhésion d’un membre à un espace de travail et gérées par un propriétaire ou administrateur d’espace. Elles sont saisies manuellement (comptes locaux ou OIDC) ou alimentées par un mapping de revendications OIDC configuré par l’administrateur. Un utilisateur peut avoir des valeurs différentes selon l’espace ; les règles RLS ne lisent que ces attributs d’espace.
- **Organisation et administration (B)** : une seule organisation par installation dans cette conception ; le schéma conserve `organization_id` pour une extension future. Le premier compte créé devient administrateur d’instance ; il crée les comptes et les espaces, et peut nommer d’autres administrateurs. OIDC : provisionnement à la première connexion selon la configuration de l’instance (IdP, domaines e-mail autorisés ou liste d’invités), sans inscription publique. L’administrateur d’instance active les fournisseurs IA externes et détient leurs clés ; le propriétaire ou administrateur de chaque espace donne le consentement d’envoi pour cet espace.

### Passerelle IA et confidentialité

- Interfaces `LLMProvider` et `EmbeddingProvider`. Ollama par défaut. Fournisseur compatible OpenAI activable par l’administrateur, avec politique de sortie et consentement par espace.
- **Lignes brutes** : Ollama ne reçoit jamais de lignes brutes de DataFrame, sans exception. Pour un fournisseur externe, le consentement de l’espace autorise l’envoi du contexte borné nécessaire à la requête (par exemple des extraits documentaires du RAG), journalisé dans l’audit ; il n’autorise jamais l’export de lignes brutes ni de secrets.
- Streaming, timeouts, annulation et repli local explicite lorsque le modèle est indisponible (les faits calculés restent affichés, sans prétendre à une explication IA).
- Registre d’outils typés : lecture seule par défaut ; toute action avec effet crée un brouillon ou exige une confirmation humaine. Budgets par exécution (étapes, temps, taille de sortie). Trace des outils exécutés visible.
- RAG isolé par espace : découpage avec source/page, recherche hybride (vecteurs + mots-clés), réponses citant les passages ; si les sources ne suffisent pas, réponse explicite.
- Langage naturel → visuel/mesure/SQL : génère un brouillon validé contre le modèle sémantique, affiche la requête et le résultat ; SQL exécuté en lecture seule sur le moteur DuckDB de l’espace (jamais sur les bases sources), requête analysée/validée, `LIMIT` et timeout ; enregistrement après confirmation.

## Expérience principale

- **Utilisateur métier** : ouvre un espace, importe un fichier, obtient les diagnostics de qualité, prépare les données par étapes visibles, publie un modèle sémantique avec ses mesures, construit un dashboard par glisser-déposer, le partage à un collègue en lecteur, demande à l’assistant d’expliquer une baisse et reçoit un brouillon de visuel ou de mesure qu’il valide.
- **Data scientist** : explore un jeu de données, construit un pipeline de features, compare des modèles avec validation croisée, lit l’importance des variables et les résidus, enregistre une version de modèle avec sa fiche, score un nouveau lot, prévoit une série avec backtest reproductible.
- **Particulier en local (A)** : lance l’installateur Windows, aucune inscription ; l’interface s’ouvre sur la boucle locale avec Ollama et le stockage local ; mêmes fonctions que B dans la limite de sa machine.
- **En entreprise (B)** : administrateur déploie Docker Compose, branche l’OIDC et une base PostgreSQL en lecture seule, crée un espace, invite des membres, consulte l’audit et les sauvegardes.

## Migration de l’existant

- Les fonctions pures de `app/analyzer.py`, `app/expert_tools.py`, `app/ml_tools.py`, `app/chart_recommender.py`, `app/ollama_client.py`, `app/agent.py` et `app/expert_assistant.py` sont extraites vers `biai_core` avec leurs tests portés au comportement près. Streamlit importe le cœur.
- Aucune nouvelle fonctionnalité produit n’est ajoutée à Streamlit, hors correctifs ; l’interface React prend le relais.
- Les écrans Streamlit sont retirés seulement quand l’équivalent React est validé par une liste de parité et des tests E2E (import, diagnostics, graphiques, experts, ML de base, assistant).
- Les invariants de confidentialité et les replis locaux existants sont conservés et testés.

## Découpage de livraison

Chaque lot est livrable et testé ; l’ordre est fixe, les lots peuvent être subdivisés.

1. **Lot 0 — Socle (C)** : monorepo/paquets, contrats et adaptateurs locaux, migrations, extraction du cœur avec tests existants, squelette API local. Rien ne change à l’écran ; Streamlit continue de fonctionner.
2. **Lot 1 — Espaces de travail, données et fondations B** : comptes locaux et OIDC, espaces et rôles, import et connecteurs lecture seule, versions immuables, étapes de préparation, qualité, secrets chiffrés, audit, file de tâches, interface React minimale (connexion, espace, catalogue, préparation, qualité), déploiement Docker Compose. Deux utilisateurs dans un même espace avec éditeur/lecteur fonctionnent ; isolation testée.
3. **Lot 2 — BI** : modèle sémantique, relations, mesures, RLS, dashboards/pages/visuels essentiels, filtres/croisés/drill-down/drill-through, brouillons et publication, actualisation, exports (PNG/PDF/CSV/XLSX), partage, lignée ; parité du parcours import + diagnostics + graphiques + experts avant retrait des écrans Streamlit concernés. Un dashboard de ventes avec RLS partagé à un lecteur est livré ; mesures testées.
4. **Lot 3 — ML tabulaire** : poste d’analyse EDA, pipelines de features, supervisé et non supervisé, validation croisée et réglage, explicabilité, registre d’expériences et fiches modèles, scoring lot et unitaire, AutoML borné.
5. **Lot 4 — Séries temporelles et NLP** : prévision, backtests, anomalies temporelles ; traitement de texte, classification, sujets, embeddings, recherche sémantique.
6. **Lot 5 — IA documentaire, agents et collaboration avancée (B complet)** : collections RAG citées, assistant orchestrant les outils, brouillons langage naturel (visuel, mesure, SQL), fournisseurs externes optionnels, agents bornés et approbations, planifications/notifications, exports/imports de sauvegarde, évaluation RAG/LLM. B est complet en self-hosted, hors ligne avec Ollama, avant le lot A.
7. **Lot 6 — Industrialisation et A** : bac à sable de code optionnel (conteneur isolé, sans réseau, limites de ressources, exécution après approbation), greffons optionnels deep learning/vision, installateur Windows A réutilisant cœur/API/web, stockage local et Ollama, migrations et sauvegardes de bureau, durcissement sécurité/performance/accessibilité, artefacts de version.

## Vérification et qualité

- Tests unitaires du cœur, tests d’intégration API/base, tests E2E Playwright des parcours critiques (import, préparation, dashboard, ML, RAG, partage), tests de migration de l’existant.
- Tests de sécurité et d’isolation : refus cross-workspace, RLS, CSRF/session, secrets absents des réponses/logs, aucun envoi de lignes brutes à un fournisseur sans consentement.
- Tests de reproductibilité : seed, versions de dataset, mesures déterministes, backtests.
- Preuves de performance sur la machine de référence (requêtes bornées, interface réactive, tâches annulables) ; audits WCAG 2.2 AA de l’interface React.

## Project-wide decisions left to the builder

- Versions exactes de Python/Node et bibliothèques (file de tâches, grille de dashboard, graphiques, analyse/compilation DAX, stockage vectoriel) tant que les contraintes ci-dessus sont respectées.
- Schémas détaillés des ressources API et des tables de métadonnées.
- Liste exacte des fonctions du sous-ensemble DAX initial et présentation des erreurs.
- Design system, mise en page des écrans et détails d’interaction.
- Seuils numériques (échantillons, limites de lignes, timeouts, budgets AutoML/agents) non fixés ci-dessus.
- Découpage, taille des chunks, embeddings et reranking par défaut.
- Format de sauvegarde/restauration et politique de rétention de l’audit.
- Contenu exact des visuels et exports de la première livraison BI, dans la liste des objectifs.
