# BI-Agent-AI Application UI and Agent Experience — Design

## Intent and why

Transformer BI-Agent-AI, actuellement présenté comme un flux Streamlit vertical, en une application d’analyse navigable où l’utilisateur importe un fichier, comprend immédiatement la qualité, découvre des visualisations adaptées et pose des questions en langage naturel à un agent local. L’expérience doit ressembler à une application produit, pas à une succession de widgets techniques.

## Goals

- Offre une navigation latérale claire : Import, Vue d’ensemble, Qualité, Visualisations, Assistant.
- Afficher sur la Vue d’ensemble les indicateurs fichier, lignes, colonnes, complétude, doublons, manquants et aberrants.
- Afficher directement après import les doublons, données manquantes et données aberrantes avec compteurs et aperçus.
- Proposer automatiquement 1 à 3 visualisations adaptées aux colonnes du fichier.
- Expliquer brièvement pourquoi chaque diagramme est adapté.
- Permettre à l’utilisateur de changer le type de diagramme proposé.
- Proposer automatiquement des questions pertinentes après l’import.
- Maintenir un assistant permanent dans une page dédiée et permettre à l’utilisateur de poser ses propres questions.
- Les réponses assistant doivent s’appuyer sur les outils pandas locaux vérifiables ; Ollama explique les résultats, sans inventer les chiffres.

## Non-goals

- Migration vers React/native desktop dans cette livraison.
- Actions automatiques de modification des données initiées par l’agent.
- Exécution de code arbitraire.
- RAG/cloud ou persistance conversationnelle permanente.
- Génération de rapports PDF.
- Authentification multi-utilisateurs.

## Anti-goals

- Afficher le chat uniquement tout en bas d’une longue page.
- Présenter des diagrammes ou réponses suggérés sans lien explicable avec les données.
- Envoyer au modèle des listes de lignes non bornées.
- Présenter une visualisation comme adaptée sans expliquer la base de sélection.
- Laisser la session en état incohérent lorsque le fichier change.

## Constraints

- Streamlit reste la plateforme d’interface.
- pandas et Plotly restent les moteurs tabulaire/graphique.
- Ollama reste le moteur local.
- Une couche UI doit être séparable de `app.py` pour éviter un nouveau fichier monolithique.
- Les données restent locales.
- Les outils agentiques autorisés restent déterministes et strictement enregistrés.
- Les suggestions sont bornées : questions proposées, graphiques proposés et historique court.
- La sélection de diagramme doit être basée sur les types de colonnes : numérique, catégorielle, date si détectée.

## Approaches

### Approach A — Refonte Streamlit avec navigation et modules UI

Remplacer le flux vertical principal par une coque applicative Streamlit avec navigation latérale, pages/session state et composants Plotly/pandas.

Trade-offs : rapide, cohérent avec la base, responsive suffisant ; limitée comparée à une application web native. **Retenue.**

### Approach B — Frontend React + API Python

Créer une SPA React et une API séparée.

Trade-offs : meilleure liberté UI et interactions avancées, mais important refactor, nouveaux packages et contrats API.

### Approach C — Personnaliser Streamlit uniquement

Appliquer uniquement du CSS et conserver `app.py`.

Trade-offs : rapide mais produit un écran fragile et maintient une architecture monolithique.

## Architecture

- `app/app.py` : point d’entrée léger, configuration page, session et routage des vues.
- `app/ui_shell.py` : styles, navigation latérale, en-têtes et cartes communes.
- `app/views.py` : vues Import, Vue d’ensemble, Qualité, Visualisations et Assistant.
- `app/chart_recommender.py` : profilage des colonnes et recommandations déterministes de diagrammes.
- `app/question_recommender.py` : génération déterministe et/ou guidée des questions proposées après import.
- `app/agent_tools.py` : outils locaux existants étendus si nécessaire.
- `app/app.py` : charge le DataFrame et fournit l’état aux vues.

Les vues ne calculent pas les faits critiques hors des modules analytiques/outils. Elles affichent les résultats ou demandent les recommandations. Le modèle ne reçoit pas le tableau brut sauf par un outil borné.

## Main Experience

1. L’utilisateur ouvre l’application.
2. Il importe un CSV/XLSX depuis la vue Import.
3. Une analyse rapide initialise les compteurs qualité et profils de colonnes.
4. La Vue d’ensemble affiche les KPI, l’aperçu et les diagnostics.
5. La Vue Visualisations affiche les recommandations adaptées et permet un changement manuel.
6. L’Assistant affiche des questions suggérées adaptées au fichier et un champ de chat permanent.
7. L’utilisateur clique une question ou saisit la sienne.
8. L’application exécute un outil local autorisé si nécessaire, puis Ollama explique le résultat vérifié.

## Chart Recommendation

- Une seule colonne numérique continue : histogramme recommandé.
- Une catégorie est considérée lisible lorsque ses valeurs uniques sont au plus 20 et représentent au plus 50 % des lignes non nulles.
- À l’inverse, une catégorie est considérée à forte cardinalité lorsque ses valeurs uniques dépassent 20 ou représentent plus de 50 % des lignes non nulles.
- Deux numériques : scatter recommandé.
- Une date + numérique : courbe temporelle recommandée.
- Une catégorie à forte cardinalité : proposer un comptage Top 10 avec avertissement, plutôt qu’un diagramme de toutes les catégories.
- Aucun résultat numérique/catégoriel adapté : afficher un état explicatif plutôt qu’un diagramme vide.
- Recommander au maximum 3 graphiques et toujours expliquer la règle utilisée.

Ces seuils sont adaptatifs et expliquent « selon la logique des données » : un nombre absolu de valeurs uniques et leur proportion parmi les lignes non nulles sont tous les deux pris en compte. Le builder peut affiner le calcul sans changer l’expérience, tant que les deux cas — lisible/forte cardinalité — restent explicites.

## Suggested Questions

- Toujours basées sur les résultats disponibles : nombre de lignes/colonnes, manquants, doublons, types, colonnes numériques et catégories.
- Exemples non fictifs : « Quelles colonnes contiennent le plus de valeurs manquantes ? », « Combien y a-t-il de doublons ? », « Quelle est la distribution de <colonne numérique> ? », « Quelle catégorie est la plus fréquente dans <colonne catégorielle> ? ».
- N’afficher que 3 à 5 suggestions pertinentes.
- Les questions sont des boutons qui alimentent directement le même flux de chat.

## Session and Data Handling

- Le DataFrame original, le DataFrame de travail, le fichier actif et l’historique sont gardés dans `st.session_state`.
- Changer de fichier réinitialise les recommandations et l’historique lié à l’ancien fichier.
- « Terminer la session » reste disponible.
- Les sessions restent locales/éphémères.

## Project-wide decisions left to the builder

- Espacements, couleurs exactes, nombres de colonnes et copies finales dans la limite du design.
- Découpage exact des helpers UI.
- Classement exact des alternatives de diagrammes si plusieurs règles s’appliquent ; expliquer le choix dans l’interface.
