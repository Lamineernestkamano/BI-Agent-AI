# BI-Agent-AI Specialist Experts Team — Design

## Intent and why

Ajouter une équipe d’experts accessibles dans l’application pour assister l’utilisateur sur les fichiers importés : Data Analyst, Data Scientist, Machine Learning, Qualité/Préparation, BI/Visualisation et Statistique. Les experts doivent être accessibles directement et être proposés/routés selon la question, avec des analyses locales reproductibles et Ollama pour l’explication.

## Goals

- Ajouter une page « Experts » avec six experts disponibles.
- Permettre la sélection directe d’un expert et l’invocation automatique par routeur.
- Chaque expert dispose d’un périmètre, d’exemples de questions et d’outils autorisés.
- Data Analyst : résumé, agrégations, profils et filtres bornés.
- Data Scientist : corrélations, segmentation, diagnostics de données et préparation d’analyse.
- Machine Learning : workflows supervisés de base, avec choix cible/features, split, entraînement, métriques et prédiction.
- Qualité : manquants, doublons, aberrants, colonnes inutiles et recommandations de préparation.
- BI : recommandations/agrégations graphiques.
- Statistique : descriptif, corrélations et tests sûrs selon les types/taille.
- Ollama peut servir de routeur de style et expliquer les sorties locales.
- Les chiffres, graphiques, métriques et entraînements critiques sont calculés avec pandas/scikit-learn ou outils locaux déterministes.

## Non-goals

- Exécution de code Python arbitraire écrit par Ollama.
- Agents externes distants ou fournisseurs IA supplémentaires.
- Clustering, tuning/ GridSearchCV ou modèles avancés dans la première livraison.
- Modification automatique du fichier ou entraînement silencieux.
- Persistance permanente des modèles sans consentement utilisateur.
- Fonctionnement distribué ou parallélisation multi-processus d’agents.

## Anti-goals

- Présenter un choix d’expert comme une spécialisation cognitive indépendante si c’est seulement un prompt/règles.
- Laisser Ollama choisir hors de la liste autorisée.
- Exécuter un entraînement ML sur des données sans target/features explicites.
- Afficher des métriques sans split ou procédure visible.
- Donner l’impression qu’un modèle entraîné est prêt pour la production.

## Constraints

- Ollama local reste disponible pour routage et langage.
- pandas, scikit-learn et les outils locaux restent les moteurs analytiques.
- Les experts sont des modules spécialisés avec contrats stricts ; ils ne sont pas des processus d’agents distants.
- Aucun outil n’exécute une expression pandas ou du code arbitraire.
- Classification/régression supervisées de base uniquement.
- Toute action d’entraînement est explicite et affiche target/features/test size/modèle.
- Les données restent locales.
- Ollama reçoit uniquement métadonnées, agrégats, métriques et contexte textuel borné ; il ne reçoit pas les lignes brutes du DataFrame.
- Si Ollama est indisponible, les analyses locales restent disponibles et la synthèse peut utiliser un modèle texte local/template, sans présenter une explication IA comme disponible.
- Les modèles entraînés restent en mémoire de session dans cette livraison ; export/persistance permanente est hors périmètre MVP.

## Approaches

### Approach A — Experts spécialisés locaux + routeur Ollama

Chaque expert est un module Python avec un prompt/périmètre et des outils autorisés. Ollama peut suggérer l’expert, mais une validation locale applique la liste autorisée. **Retenue.**

Trade-offs : rapide à intégrer, explicable, pas de processus distants ; les spécialistes sont des profils outillés plutôt que six processus IA indépendants.

### Approach B — Sous-agents Ollama totalement indépendants

Créer six appels Ollama séparés avec prompts, mémoire et outils.

Trade-offs : plus proche de « sous-agents IA », mais plus coûteux, plus difficile à vérifier et sans gain déterministe si les outils restent locaux.

### Approach C — API externe d’agents

Déléguer à une plateforme tierce.

Trade-offs : orchestration avancée, mais fournisseur externe, données sorties du périmètre local et coût.

## Architecture

- `app/expert_registry.py` : catalogue des experts, descriptions, exemples et noms d’outils.
- `app/expert_router.py` : routage déterministe + suggestion Ollama validée.
- `app/experts/` : modules spécialisés par expert.
- `app/ml_tools.py` : validation, split, entraînement supervisé de base, métriques et prédictions.
- `app/views.py` : vue Experts et intégration assistant.
- `app/app.py` : état dataset et navigation vers Experts.

Les experts peuvent répondre par texte à partir d’outils locaux ou déclencher une action explicite. Aucun expert ne doit recevoir directement le DataFrame brut si un outil borné suffit.

## Main Experience

1. L’utilisateur importe un fichier.
2. Il ouvre la page Experts.
3. Il choisit directement un expert ou pose une question au routeur.
4. Le routeur valide un expert autorisé ou affiche les suggestions manuelles si Ollama est indisponible.
5. L’expert affiche ses exemples et outils disponibles.
6. Pour une analyse, l’expert exécute un outil local et Ollama explique les résultats.
7. Pour le Machine Learning, l’utilisateur choisit target/features/test size/modèle puis confirme l’entraînement.
8. L’application affiche métriques, split et limites, puis propose une prédiction sur saisie si applicable.

## Machine Learning

- Classification/régression supervisées de base.
- Modèles recommandés à implémenter : régression linéaire/logistique, RandomForest classifier/regressor, selon la cible.
- Détection explicite automatique de tâche possible, mais confirmation utilisateur obligatoire.
- Split train/test avec proportion configurable, seed fixe.
- Prétraitement local explicite pour numériques/catégorielles (imputation/simple encoding).
- Métriques : classification accuracy, precision, recall, F1, matrice de confusion ; régression MAE, RMSE, R2.
- Refus clair pour target absente, trop peu de lignes, classes rares, fuite évidente ou colonnes non compatibles.
- Politique prudente retenue : au moins 100 lignes au total ; au moins 20 observations par classe pour la classification ; split test par défaut 20 % ; avertissement en cas de fuite probable.
- Aucun tuning/GridSearchCV dans cette livraison.

## Expert Scope

- Data Analyst : agrégations, profil, filtres bornés.
- Data Scientist : corrélation, hypothèses descriptives, segmentation et préparation.
- Machine Learning : workflow supervisé.
- Qualité : qualité données et recommandations.
- BI : graphiques et agrégations.
- Statistique : descriptif/corrélation/tests sûrs.

## Session and Privacy

- Les experts travaillent sur le DataFrame de la session.
- Les modèles entraînés sont gardés uniquement dans la session jusqu’à export/persistance future.
- Aucun modèle, fichier ou donnée n’est envoyé hors Ollama local.
- Les résultats restent reproductibles via seed/test size.

## Project-wide decisions left to the builder

- Mise en page exacte de la page Experts.
- Règles exactes de fallback de routeur si plusieurs experts sont pertinents.
- Choix exact des algorithmes de base parmi ceux approuvés.
