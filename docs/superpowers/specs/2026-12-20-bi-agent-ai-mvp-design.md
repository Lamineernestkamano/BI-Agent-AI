# BI-Agent-AI MVP Durable — Conception

## Intent

Livrer une application locale Streamlit utilisable par des analystes non techniques pour importer des données CSV/XLSX, évaluer leur qualité, comprendre les anomalies détectées, appliquer des corrections guidées en prévisualisation, puis exporter les données corrigées.

Le public principal comprend les analystes BI, les PME sans équipe data dédiée et les enseignants ou étudiants. Le produit doit être compréhensible sans connaissance approfondie de pandas ou de Python.

## Goals

- Importer des fichiers CSV et XLSX avec des messages d’erreur compréhensibles.
- Afficher un aperçu des données et des indicateurs globaux de qualité.
- Détecter les valeurs manquantes, doublons, nombres stockés en texte, valeurs négatives/incohérentes selon le contexte des données, valeurs extrêmes et colonnes à examiner.
- Permettre les corrections guidées suivantes :
  - remplacement des valeurs manquantes ;
  - traitement des doublons ;
  - conversion des nombres stockés en texte ;
  - traitement des valeurs négatives ou incohérentes ;
  - traitement des valeurs extrêmes.
- Toute transformation doit être prévisualisable avant application.
- Les données originales doivent rester disponibles et une restauration doit être possible.
- Exporter les données corrigées en CSV ou XLSX.
- Fonctionner localement sans authentification ni service IA externe requis.
- Faire passer les tests automatisés pertinents et documenter l’installation et l’exécution.

## Non-goals

- Assistant conversationnel IA dans cette livraison.
- Authentification multi-utilisateurs ou partage distant.
- Reprise de session après redémarrage de l’application.
- Rapport PDF/HTML ou tableaux de bord riches pilotés par IA.
- Connexion directe à des bases de données ou entrepôts.
- Suppression automatique de données sans confirmation.

## Anti-goals

- Modifier silencieusement les données source.
- Présenter une correction comme garantie alors qu’elle dépend du métier.
- Ajouter une dépendance à un fournisseur IA pour les fonctions essentielles.
- Faire croire qu’un score de qualité unique suffit à valider une analyse.

## Constraints

- Streamlit reste la couche d’interface pour limiter le coût de migration.
- pandas reste le moteur tabulaire actuel.
- Plotly reste la bibliothèque de visualisation actuelle.
- Le format d’entrée est limité à CSV/XLSX pour le MVP.
- CSV : détection automatique du séparateur ; UTF-8 en priorité, puis repli latin-1.
- XLSX : la première feuille est chargée automatiquement.
- Convention numérique par défaut : locale française (virgule décimale, espace ou point pour les milliers).
- Les textes commençant par zéro sont protégés ; l’utilisateur peut aussi désigner explicitement des colonnes comme identifiants.
- Taille maximale actuelle : 200 Mo.
- Les sessions sont éphémères : aucune reprise après redémarrage de l’application.
- Les données ne doivent pas être stockées dans des fichiers temporaires persistants non nécessaires.
- Les fichiers téléchargés doivent être traités localement.
- Les transformations doivent suivre un flux prévisualisation puis confirmation.
- Les exports doivent être produits à la demande et ne doivent pas persister automatiquement.
- Python, pandas, Streamlit, openpyxl, Plotly et les dépendances associées doivent être déclarés dans `requirements.txt`.

## Approaches

### Approach A — Durcir le produit Streamlit actuel

Conserver Streamlit/pandas/Plotly, renforcer les modules existants, fiabiliser les sessions en mémoire, structurer l’interface et étendre les tests.

Trade-offs : migration rapide, faible coût, mais moins adapté à un grand nombre d’utilisateurs simultanés et à une architecture distribuée.

### Approach B — Refondre en API + interface web

Séparer domaine, API, persistance et interface web.

Trade-offs : meilleur découplage et évolutivité, mais délai important avant un MVP utilisable et rupture avec la base actuelle.

### Approach C — Ajouter un assistant IA dès maintenant

Ajouter des interactions en langage naturel et des recommandations générées.

Trade-offs : forte valeur potentielle, mais fournisseurs, confidentialité, coûts et exactitude des réponses deviennent des exigences majeures hors périmètre.

**Approche retenue : A.** Elle répond au besoin local immédiat et conserve les technologies déjà présentes.

## Architecture

Le produit reste une application monolithe Streamlit organisée autour de modules simples :

- `app/analyzer.py` : chargement, analyse et détection.
- `app/analyzer.py` ou des modules spécialisés : transformations en données nouvelles, sans mutation en place.
- `app/app.py` : orchestration Streamlit et présentation.
- `app/session_storage.py` : session uniquement éphémère dans le runtime Streamlit, sans reprise après redémarrage.
- `tests/` : tests unitaires des fonctions d’analyse/transformation et tests d’intégration ciblés.

Les fonctions d’analyse ne doivent pas recevoir l’état Streamlit comme paramètre. Les fonctions de transformation prennent un DataFrame et des options explicites, puis retournent un nouveau DataFrame.

L’application doit conserver au minimum :

- DataFrame original ;
- DataFrame de travail ;
- DataFrame en prévisualisation ;
- nom du fichier ;
- empreinte du fichier ;
- état des actions appliquées.

Les sessions ne doivent pas utiliser `pickle` ni écrire les jeux de données dans des fichiers temporaires persistants.

## Main Experience

1. L’utilisateur ouvre l’application locale.
2. Il importe un fichier CSV ou XLSX.
3. L’application charge le fichier et affiche un état de succès ou une erreur exploitable.
4. Elle affiche les indicateurs clés, l’aperçu et les rapports de qualité.
5. Les anomalies sont présentées comme des résultats à examiner, avec contexte et compte.
6. L’utilisateur choisit une transformation.
7. L’application affiche une prévisualisation et les effets attendus.
8. L’utilisateur confirme l’application, annule ou restaure les données originales.
9. L’utilisateur exporte le DataFrame de travail en CSV ou XLSX.

Le DataFrame original reste inchangé. Une transformation appliquée remplace uniquement le DataFrame de travail.

## Corrections

### Valeurs manquantes

- Proposer moyenne, médiane, mode ou valeur personnalisée selon l’adaptation au type de colonne.
- La moyenne et la médiane sont disponibles seulement pour les colonnes numériques.
- Le mode est disponible pour les types compatibles.
- Une valeur personnalisée doit être validée selon le type de colonne.
- La prévisualisation doit indiquer le nombre de cellules qui seraient modifiées.

### Doublons

- Présenter les lignes dupliquées.
- Définir un doublon par égalité sur toutes les colonnes.
- Permettre au moins les actions « marquer pour examen » et « supprimer les doublons » selon la politique choisie par l’utilisateur.
- La suppression doit utiliser une stratégie explicite : conserver la première ligne, la dernière ligne ou autre option si elle est retenue lors de l’implémentation.
- La prévisualisation doit indiquer le nombre de lignes supprimées.

### Nombres stockés en texte

- Détecter les colonnes textuelles convertibles.
- Prendre en compte la locale française : virgule décimale et séparateurs d’espace ou de point pour les milliers.
- Signaler plutôt que convertir automatiquement les valeurs ambiguës.
- Ne jamais convertir automatiquement les textes commençant par zéro ; permettre à l’utilisateur de marquer ou exclure des colonnes identifiants.
- Proposer une conversion avec prévisualisation.
- Ne convertir que sur confirmation.
- Les identifiants tels que codes commençant par zéro ne doivent pas être convertis automatiquement.

### Valeurs négatives ou incohérentes

- Le terme « incohérent » doit rester explicite : toute règle dépend des colonnes ou du domaine.
- Pour le MVP, les négatifs numériques sont signalés par défaut.
- D’autres règles doivent être proposées seulement lorsqu’elles peuvent être inférées de manière sûre ou sélectionnées explicitement par l’utilisateur.
- Les actions possibles sont examen, remplacement par une valeur saisie ou suppression des lignes concernées, avec confirmation.
- La suppression retire entièrement les lignes choisies du DataFrame de travail.

### Valeurs extrêmes

- Utiliser IQR comme détection initiale.
- Présenter les limites, le nombre et les valeurs concernées.
- Ne pas supprimer automatiquement.
- Permettre examen, remplacement par une valeur saisie ou suppression des lignes concernées sur confirmation.
- La suppression retire entièrement les lignes choisies du DataFrame de travail.

## Export

- Ajouter des actions « Télécharger CSV » et « Télécharger XLSX » pour le DataFrame de travail.
- CSV : encodage UTF-8 avec BOM pour préserver l’affichage dans Excel.
- XLSX : générer un fichier `.xlsx` avec openpyxl via pandas.
- L’export CSV utilise le point-virgule comme séparateur et la virgule décimale pour l’usage Excel français.
- L’export doit refléter exactement le DataFrame de travail au moment du téléchargement.
- Aucun fichier exporté n’est écrit automatiquement sur le serveur.
- Aucun rapport PDF/HTML n’est livré dans cette étape.

## Session and Privacy

- La session vit seulement dans l’état Streamlit associé à l’exécution active.
- Elle n’est pas reprise après redémarrage ou redéploiement.
- Aucun jeu de données ne doit être enregistré dans `pickle` ou dans une session persistante.
- Les fichiers temporaires éventuels doivent être supprimés ou gérés sans rétention inutile.
- Les données restent locales au processus exécutant l’application.

## Restoration and Quality Indicators

- « Restaurer les données originales » remet le DataFrame de travail à une copie de l’import original et efface la prévisualisation en cours.
- Le tableau de bord qualité inclut complétude, unicité, types/convertibilité, anomalies (négatifs/extrêmes) et un score synthétique global.
- Le score synthétique est la moyenne simple des scores de complétude et d’unicité, conformément à l’implémentation actuelle.
- Les KPI doivent afficher leurs définitions courtes afin qu’un utilisateur non technique puisse distinguer chaque mesure.
- Les conversions numériques acceptent les formes françaises évidentes ; les cas ambigus demandent une confirmation.
- « Marquer pour examen » est une sélection en interface/session uniquement et n’ajoute pas de colonne au jeu exporté.

## Testing

- Les tests existants doivent être regroupés sous `tests/` et exécutables par une commande documentée.
- Ajouter des tests avant les nouvelles implémentations pour les règles de transformation.
- Cibles minimales :
  - chargement CSV/XLSX et formats invalides ;
  - détection des anomalies ;
  - transformations sans mutation de l’entrée ;
  - prévisualisation et comptages d’effet ;
  - conversion numérique sûre ;
  - doublons et stratégie de conservation ;
  - export CSV/XLSX ;
  - fichiers vides ou invalides ;
  - limites de taille.
- Les tests doivent couvrir les cas limites et comportements non destructifs.

## Documentation and Setup

- Remplir `README.md` avec présentation, prérequis, installation Windows, lancement Streamlit, tests et limitations.
- Remplir `requirements.txt` avec les dépendances nécessaires et versions compatibles.
- Documenter que l’application est locale et que les sessions ne survivent pas à un redémarrage.
- Retirer les scripts de démonstration racine ou les déplacer dans une zone dédiée si ils restent nécessaires.

## Project-wide decisions left to the builder

- Découpage exact des modules spécialisés sous `app/`.
- Bibliothèque de test exacte, tant qu’elle reste compatible avec l’environnement Python.
- Présentation finale des écrans Streamlit.
- Stratégie exacte pour les règles « incohérentes » configurables, tant qu’elle reste sûre et explicite.

