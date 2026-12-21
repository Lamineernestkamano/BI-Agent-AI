# BI-Agent-AI Agent Local — Conception

## Intent and why

Compléter l’application BI Streamlit avec une première expérience d’agent IA locale : après l’import d’un fichier, l’utilisateur voit immédiatement les doublons, les données aberrantes et les données manquantes, puis peut poser des questions en langage naturel sur le jeu importé. L’objectif est une réponse locale, vérifiable et limitée aux données visibles, avec Ollama.

## Goals

- Afficher dès l’import des cartes et tableaux résumant les doublons, les données manquantes et les données aberrantes.
- Expliquer les indicateurs sans masquer les lignes ou colonnes concernées.
- Fournir un chat agentique utilisant Ollama à l’adresse configurable `OLLAMA_URL`, par défaut `http://localhost:11434`, avec le modèle configurable `OLLAMA_MODEL`, par défaut `qwen2.5:7b`.
- Faire produire les chiffres critiques par des outils Python locaux autorisés, puis les expliquer avec le modèle.
- Conserver une mémoire courte de conversation dans la session Streamlit.
- Gérer clairement Ollama indisponible, modèle absent et réponse invalide.
- Conserver les données et réponses hors services externes.

## Non-goals

- Actions de préparation automatiques initiées par le modèle.
- Exécution de code arbitraire.
- Appels réseau externes autres que Ollama.
- RAG/cloud, authentification multi-utilisateurs ou persistance long terme.
- Mémoire permanente ou plusieurs agents spécialisés.

## Anti-goals

- Présenter des chiffres inventés par le modèle comme des faits calculés.
- Envoyer tout le tableau brut au modèle alors qu’un résumé ou un outil déterministe suffit.
- Permettre au modèle de modifier silencieusement les données.
- Bloquer l’application lorsqu’Ollama est arrêté.

## Constraints

- Streamlit, pandas et Plotly restent les technologies principales.
- Le backend IA est Ollama local.
- L’agent est limité au périmètre « analyse et réponses en langage naturel sur les données importées ».
- Les outils disponibles sont strictement autorisés : résumé, types, statistiques, manquants, doublons, aberrants et aperçu filtré.
- Les données critiques sont calculées localement avant toute réponse narrative.
- La mémoire de conversation est éphémère dans `st.session_state`.
- Un outil doit recevoir des paramètres validés et retourner des résultats JSON sérialisables.
- Aucun secret ou clé API n’est requis.

## Approaches

### Approach A — Hybride Ollama + outils Python

Ollama choisit ou reçoit une demande structurée, puis des outils Python déterministes calculent les données. Le modèle explique les résultats.

Trade-offs : meilleur contrôle et moins d’hallucinations, avec plus de code d’outillage qu’un prompt direct. **Retenue.**

### Approach B — Ollama seul avec contexte tableau résumé

Envoyer un résumé ou les données au modèle et lui demander une réponse.

Trade-offs : rapide à construire, mais chiffres moins vérifiables et contexte potentiellement volumineux.

### Approach C — RAG local

Indexer les données, rechercher les passages pertinents puis générer une réponse.

Trade-offs : utile sur de grands jeux, mais hors périmètre immédiat et inutile si les outils déterministes répondent mieux.

## Architecture

- `app/analyzer.py` : calculs déterministes existants et utilitaires d’agrégation sûrs.
- `app/agent_tools.py` : registre des outils autorisés, validation des paramètres et appels pandas.
- `app/ollama_client.py` : configuration, appel HTTP Ollama et gestion des erreurs.
- `app/agent.py` : boucle d’agent limitée, historique court, sélection/exécution des outils et prompt final.
- `app/app.py` : section diagnostics immédiats après import et panneau de chat.

Un outil ne reçoit jamais une expression pandas arbitraire ni du code à exécuter. La boucle de l’agent ne doit autoriser que les noms présents dans le registre. Les sorties peuvent être bornées (nombre de lignes et taille de texte) avant exposition au modèle.

## Main Experience

1. L’utilisateur importe un fichier.
2. Le tableau de bord charge les données.
3. Une première rangée affiche les compteurs de doublons, valeurs manquantes et données aberrantes.
4. Des sections extensibles présentent les colonnes/lignes concernées.
5. Un panneau « Agent IA » apparaît.
6. L’utilisateur pose une question.
7. L’application exécute éventuellement un outil autorisé, construit un contexte vérifié et interroge Ollama.
8. L’application affiche la réponse, les outils utilisés et un message explicite si Ollama ou le modèle est indisponible.

## Agent Interface

- Le chat accepte une question en langage naturel et affiche l’historique court de session.
- Les outils sont choisis par une sortie JSON structurée du modèle ou, si ce format échoue, par une classification locale minimale des intentions.
- Les outils retournent des objets sérialisables et bornés.
- Le résultat final doit distinguer les faits calculés, les interprétations et les limites.
- Toute erreur outil/Ollama est visible et n’est pas transformée en réponse de succès.

## Diagnostics immédiats

- Les doublons sont les lignes supplémentaires selon `pandas.DataFrame.duplicated(keep="first")`, avec aperçu des lignes en doublon.
- Les données manquantes sont comptées par cellule et exposées par colonne.
- Les données aberrantes utilisent les limites IQR existantes pour les colonnes numériques ; les valeurs hors bornes sont listées ou bornées dans l’aperçu.
- Les compteurs doivent refléter le même DataFrame de travail utilisé par l’application.

## Project-wide decisions left to the builder

- Format exact de sortie JSON de l’agent, tant qu’il est validé et limité aux outils autorisés.
- Bibliothèque HTTP Ollama (`requests`/stdlib), tant que l’URL est configurable et les délais gérés.
- Présentation exacte du panneau Streamlit.
- Limite exacte de lignes contextuelles, tant qu’elle évite les réponses volumineuses.
