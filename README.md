# BI Agent AI

Application Streamlit locale pour analyser des fichiers CSV/XLSX, afficher les diagnostics de qualité et interroger les données avec un agent local Ollama.

## Prérequis

- Windows 10/11
- Python 3.10 ou supérieur
- Ollama installé pour le chat agentique

## Installation

Depuis PowerShell :

```powershell
cd C:\BI-Agent-AI
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Installer un modèle Ollama, par exemple :

```powershell
ollama pull qwen2.5:7b
```

## Lancement

```powershell
streamlit run app/app.py
```

L’application affiche immédiatement les compteurs de doublons, valeurs manquantes et valeurs aberrantes après l’import d’un CSV/XLSX. La section Agent IA utilise Ollama à `http://localhost:11434` avec `qwen2.5:7b` par défaut ; l’URL et le modèle peuvent être modifiés dans l’interface.

## Tests

```powershell
python -m unittest discover -s tests -p "test*.py" -v
```

## Confidentialité et limites

- Les fichiers sont traités localement par l’application.
- Aucun fournisseur IA externe n’est requis.
- Ollama doit être démarré pour utiliser le chat.
- L’agent est limité à des outils d’analyse locaux autorisés ; il ne peut pas exécuter du code arbitraire ou modifier les données automatiquement.
- Les sessions sont temporaires et ne constituent pas une persistance des données à long terme.
