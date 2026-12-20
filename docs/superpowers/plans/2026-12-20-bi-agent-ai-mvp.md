# BI-Agent-AI MVP Durable Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Durcir BI-Agent-AI en une application Streamlit locale fiable pour importer CSV/XLSX, analyser la qualité, appliquer des corrections guidées en prévisualisation et exporter les données corrigées.

**Architecture:** Conserver Streamlit/pandas/Plotly et le découpage actuel `app/app.py`, `app/analyzer.py`, `app/session_storage.py`, mais remplacer le stockage persistant de session par un état éphémère Streamlit, centraliser les transformations dans des fonctions DataFrame immuables et garder l’interface comme orchestration. Les fonctionnalités d’analyse restent testables hors Streamlit.

**Tech Stack:** Python, Streamlit, pandas, openpyxl, Plotly.

**Spec:** `C:\BI-Agent-AI\docs\superpowers\specs\2026-12-20-bi-agent-ai-mvp-design.md`

## Global Constraints

- Streamlit reste la couche d’interface.
- pandas reste le moteur tabulaire.
- Plotly reste la bibliothèque de visualisation.
- Formats d’entrée uniquement CSV/XLSX.
- Taille maximale : 200 Mo par fichier.
- CSV : détection automatique du séparateur, UTF-8 puis repli latin-1.
- XLSX : première feuille automatiquement.
- Convention numérique : locale française, virgule décimale, espace ou point pour les milliers.
- Identifiants commençant par zéro protégés ; colonnes identifiants sélectionnables par l’utilisateur.
- Sessions éphémères, sans reprise après redémarrage.
- Export corrigé : CSV point-virgule/virgule décimale et XLSX.
- Toute transformation retourne un nouveau DataFrame et nécessite prévisualisation puis confirmation.
- Score synthétique : moyenne simple complétude + unicité.

**Repository prerequisite:** `C:\BI-Agent-AI` n’est pas actuellement initialisé comme dépôt Git dans l’environnement inspecté. Avant les étapes de commit, l’exécuteur doit confirmer le dépôt attendu, initialiser Git si ce projet doit être versionné ici, puis vérifier qu’aucun fichier hors périmètre n’est staged. Les commandes `git add/commit` du plan supposent ce dépôt actif.

## Review Focus

- **Fichier CSV latin-1, séparateur non standard ou vide :** import doit avoir un comportement déterministe et afficher une erreur utilisable. Test owning task : `tests/test_analyzer.py::test_load_dataset_fallback...`.
- **Valeur numérique française ambiguë :** ne pas convertir silencieusement les formes ambiguës ; demander confirmation. Test owning task : `tests/test_transformations.py::test_numeric_text_ambiguous_requires_confirmation`.
- **Identifiant commençant par zéro :** ne jamais convertir automatiquement. Test owning task : `tests/test_transformations.py::test_numeric_text_leading_zero_not_auto_converted`.
- **Suppression de doublons ou anomalies :** ne supprimer que sur confirmation et supprimer des lignes dans la copie de travail. Test owning task : `tests/test_transformations.py::test_duplicate_removal...`.
- **Export CSV/XLSX :** exporter exactement le DataFrame de travail, avec séparateur/décimales français pour CSV. Test owning task : `tests/test_exports.py`.

---

### Task 1: Stabiliser l’environnement et les tests

**Files:**
- Create: `tests/test_analyzer.py` (remplacer/organiser le test courant si nécessaire)
- Modify: `requirements.txt`
- Modify: `README.md`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: environnement Python/venv du projet.
- Produces: une commande de test reproductible avec `python -m unittest discover -s tests -p 'test_*.py'`.

- [ ] **Step 1: Définir les dépendances minimales dans `requirements.txt`**

Indiquer Streamlit, pandas, openpyxl, Plotly et les dépendances directement nécessaires. Ne pas copier l’environnement complet du `.venv`.

- [ ] **Step 2: Ajouter les commandes d’installation, lancement et tests au `README.md`**

Documenter Windows : création/activation du `.venv`, `pip install -r requirements.txt`, `python -m streamlit run app/app.py`, tests. Mentionner les formats, la limite 200 Mo, l’absence de reprise de session et l’absence de rapport PDF/HTML.

- [ ] **Step 3: Vérifier que les tests découvrables passent**

Run: `python -m unittest discover -s tests -p 'test_*.py'`

Expected: tous les tests sous `tests/` passent.

- [ ] **Step 4: Commit**

Run: `git add requirements.txt README.md .gitignore tests/test_analyzer.py`

Run: `git commit -m "chore: establish reproducible MVP setup"`

### Task 2: Remplacer les sessions persistantes par un état éphémère

**Files:**
- Modify: `app/session_storage.py`
- Modify: `app/app.py`
- Test: `tests/test_session_storage.py`

**Interfaces:**
- Consumes: API Streamlit `session_state`, `query_params` et rerun.
- Produces: `get_or_create_session_id() -> str` reste disponible ; `save_session(session_id, data)`, `load_session(session_id)` et `cleanup_expired_sessions()` deviennent compatibles avec un état éphémère sans persistance disque.

- [ ] **Step 1: Écrire les tests de session**

Tester que deux appels sur une session active retournent le même identifiant dans le contexte mocké, qu’aucun fichier n’est créé sous le dossier temporaire et qu’une session expirée/réinitialisée ne reprend pas de données.

- [ ] **Step 2: Exécuter les tests et vérifier qu’ils échouent sur le code persistant actuel**

Run: `python -m unittest tests/test_session_storage.py -v`

Expected: FAIL car les fonctions écrivent encore `pickle`/fichiers.

- [ ] **Step 3: Retirer `pickle`, fichiers `session.pkl`, durée de 4 heures et nettoyage disque**

Garder au plus une identité de session de navigation ; utiliser `st.session_state` pour les DataFrames pendant l’exécution active. Ne pas sérialiser les données.

- [ ] **Step 4: Exécuter les tests**

Run: `python -m unittest tests/test_session_storage.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

Run: `git add app/session_storage.py app/app.py tests/test_session_storage.py`

Run: `git commit -m "fix: make sessions ephemeral"`

### Task 3: Fiabiliser l’import CSV/XLSX

**Files:**
- Modify: `app/analyzer.py`
- Modify: `app/app.py`
- Test: `tests/test_analyzer.py`

**Interfaces:**
- Consumes: chemin ou objet de fichier Streamlit.
- Produces: `load_dataset(file_source) -> pd.DataFrame`.

- [ ] **Step 1: Ajouter les tests d’import**

Tester CSV UTF-8 point-virgule, CSV UTF-8 virgule, repli latin-1, fichier vide, extension invalide, fichier >200 Mo, XLSX première feuille et DataFrame vide.

- [ ] **Step 2: Exécuter les tests et vérifier qu’au moins un cas échoue avant correction**

Run: `python -m unittest tests/test_analyzer.py -v`

Expected: au moins un échec ciblé sur séparateur/encodage ou limites.

- [ ] **Step 3: Implémenter la politique d’import**

Détecter automatiquement le séparateur CSV ; essayer UTF-8 puis latin-1 ; charger la première feuille XLSX ; appliquer la limite 200 Mo ; conserver les messages d’erreur actuels ou les rendre plus explicites.

- [ ] **Step 4: Exécuter les tests d’import**

Run: `python -m unittest tests/test_analyzer.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

Run: `git add app/analyzer.py app/app.py tests/test_analyzer.py`

Run: `git commit -m "fix: harden CSV and XLSX loading"`

### Task 4: Centraliser les analyses et le score qualité

**Files:**
- Modify: `app/analyzer.py`
- Test: `tests/test_analyzer.py`

**Interfaces:**
- Produces: `analyze_dataframe(df) -> dict` conserve les clés `overview`, `column_types`, `missing_values`, `numeric_statistics`.
- Produces: `calculate_quality_score(df) -> dict` conserve les clés actuelles et utilise `(completeness_score + uniqueness_score) / 2`.

- [ ] **Step 1: Ajouter les tests pour DataFrame vide, complétude, unicité et score**

Tester 0 ligne/0 colonne, valeurs manquantes, doublons et formule `(complétude + unicité)/2`.

- [ ] **Step 2: Exécuter les tests avant toute modification**

Run: `python -m unittest tests/test_analyzer.py -v`

Expected: les tests de qualité cible passent ou échouent selon les écarts documentés.

- [ ] **Step 3: Corriger les calculs sans changer les signatures publiques**

Gérer les DataFrames vides avec `ValueError`, empêcher la division par zéro, arrondir les pourcentages à 2 décimales.

- [ ] **Step 4: Exécuter les tests**

Run: `python -m unittest tests/test_analyzer.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

Run: `git add app/analyzer.py tests/test_analyzer.py`

Run: `git commit -m "test: stabilize quality analysis"`

### Task 5: Implémenter les transformations immuables

**Files:**
- Modify: `app/analyzer.py`
- Create: `tests/test_transformations.py`

**Interfaces:**
- Produces: `fill_missing_values(df, column, strategy, custom_value=None) -> pd.DataFrame`.
- Produces: `remove_duplicates(df, keep) -> pd.DataFrame`, `keep` est `first` ou `last`.
- Produces: `convert_numeric_text_column(df, column) -> pd.DataFrame`.
- Produces: `replace_or_remove_values(df, column, indices, replacement=None) -> pd.DataFrame`, où `replacement=None` supprime les lignes.
- Produces: `replace_outlier_rows(df, column, lower_limit, upper_limit, replacement=None) -> pd.DataFrame`, où `replacement=None` supprime les lignes.

- [ ] **Step 1: Écrire les tests de transformation immuable**

Ajouter tests pour absence de mutation, valeurs manquantes, doublons first/last, conversion évidente française, ambiguïtés, identifiants commençant par zéro, remplacement négatif/extrême et suppression de lignes.

- [ ] **Step 2: Exécuter les tests et vérifier l’échec initial**

Run: `python -m unittest tests/test_transformations.py -v`

Expected: FAIL sur fonctions absentes ou comportements non implémentés.

- [ ] **Step 3: Implémenter les fonctions minimales dans `app/analyzer.py`**

Chaque fonction retourne une copie ; aucune ne modifie l’entrée. La conversion française doit accepter les formes évidentes et refuser les valeurs ambiguës avec `ValueError`. Les valeurs commençant par zéro sont protégées par défaut.

- [ ] **Step 4: Exécuter les tests**

Run: `python -m unittest tests/test_transformations.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

Run: `git add app/analyzer.py tests/test_transformations.py`

Run: `git commit -m "feat: add guided immutable transformations"`

### Task 6: Construire les flux de prévisualisation et confirmation

**Files:**
- Modify: `app/app.py`
- Test: `tests/test_app_workflows.py`

- [ ] **Step 1: Ajouter les tests du modèle de workflow**

Tester qu’une prévisualisation ne remplace pas `working_df`, qu’une annulation efface `pending_df`, qu’une application remplace `working_df` et qu’une restauration remet une copie originale.

- [ ] **Step 2: Exécuter les tests avant intégration Streamlit**

Run: `python -m unittest tests/test_app_workflows.py -v`

Expected: FAIL si le modèle de workflow n’est pas isolé.

- [ ] **Step 3: Extraire les transitions d’état nécessaires dans un module testable**

Créer les fonctions minimales dans `app/app.py` ou un module dédié `app/workflows.py` ; garder les widgets Streamlit hors des fonctions de transition.

- [ ] **Step 4: Brancher chaque correction sur prévisualiser/appliquer/annuler/restaurer**

Ajouter les contrôles pour doublons, nombres en texte, négatifs/incohérents et extrêmes ; afficher le nombre d’éléments ou lignes affectés.

- [ ] **Step 5: Exécuter les tests de workflow**

Run: `python -m unittest tests/test_app_workflows.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

Run: `git add app/app.py app/workflows.py tests/test_app_workflows.py`

Run: `git commit -m "feat: add preview and confirmation workflows"`

### Task 7: Ajouter les exports CSV/XLSX

**Files:**
- Create: `app/exporters.py`
- Modify: `app/app.py`
- Test: `tests/test_exports.py`

**Interfaces:**
- Produces: `export_csv(df) -> bytes`.
- Produces: `export_xlsx(df) -> bytes`.

- [ ] **Step 1: Écrire les tests d’export**

Tester CSV point-virgule, virgule décimale, BOM UTF-8 ; XLSX lisible avec openpyxl ; aucun fichier serveur persisté.

- [ ] **Step 2: Exécuter les tests et vérifier l’échec initial**

Run: `python -m unittest tests/test_exports.py -v`

Expected: FAIL sur fonctions absentes.

- [ ] **Step 3: Implémenter les exports en mémoire dans `app/exporters.py`**

CSV : `sep=';'`, UTF-8 BOM, conversion décimale européenne. XLSX : buffer mémoire via openpyxl.

- [ ] **Step 4: Brancher les boutons Streamlit sur les bytes produits**

Les noms de fichiers peuvent être dérivés du nom importé ; ne pas écrire automatiquement sur disque.

- [ ] **Step 5: Exécuter les tests d’export**

Run: `python -m unittest tests/test_exports.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

Run: `git add app/exporters.py app/app.py tests/test_exports.py`

Run: `git commit -m "feat: export corrected data"`

### Task 8: Validation finale et documentation

**Files:**
- Modify: `README.md`
- Modify: `requirements.txt`
- Modify: `app/app.py`
- Test: `tests/`

- [ ] **Step 1: Exécuter toute la suite testable**

Run: `python -m unittest discover -s tests -p 'test_*.py'`

Expected: tous les tests passent.

- [ ] **Step 2: Vérifier le démarrage Streamlit**

Run: `python -m streamlit run app/app.py`

Expected: application accessible localement sans erreur au démarrage.

- [ ] **Step 3: Effectuer un parcours manuel CSV puis export**

Importer un CSV simple, voir les KPI, prévisualiser une correction, appliquer, restaurer et télécharger CSV/XLSX.

- [ ] **Step 4: Vérifier le diff et les contraintes**

Contrôler qu’aucun `pickle`, stockage persistant de données, secret ou dépendance IA n’a été ajouté ; vérifier la liste des fichiers modifiés.

- [ ] **Step 5: Commit final**

Run: `git add README.md requirements.txt app tests`

Run: `git commit -m "feat: complete durable BI Agent AI MVP"`

