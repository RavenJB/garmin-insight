# Installation locale

## Prérequis

- Python 3.12+ (la dépendance Garmin officielle requiert 3.12+).
- Node.js 20.19+ ou 22.12+ et npm 10+.
- Windows, macOS ou Linux avec un navigateur actuel.

## Windows

À la racine du dépôt :

```powershell
./scripts/install.ps1
./scripts/dev.ps1
```

Les scripts créent un environnement virtuel et installent les dépendances. Le code de jumelage s’affiche dans le terminal FastAPI; entrez-le uniquement dans la page locale. Pour la démo seule, choisissez l’action de démonstration et n’entrez pas de clé Garmin.

## Serveur local de production

```powershell
cd frontend
npm ci
npm run build
cd ..
./.venv/Scripts/Activate.ps1
python -m uvicorn backend.garmin_insight.main:app --host 127.0.0.1 --port 8000
```

Ouvrez `http://127.0.0.1:8000`. Conservez le terminal ouvert pour voir le code initial de jumelage. Ne changez pas l’adresse d’écoute en `0.0.0.0`.
