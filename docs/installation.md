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

## macOS et Linux

Installez Python 3.12+, Node.js 20.19+ ou 22.12+ et npm 10+. À la racine du dépôt, lancez :

```bash
bash scripts/install.sh
bash scripts/dev.sh
```

L’application ouvre son interface sur `http://127.0.0.1:5173` et son API locale sur `http://127.0.0.1:8000`. Le terminal affiche le code de jumelage à usage unique. Gardez ce terminal ouvert; l’arrêt du backend invalide la session et demande un nouveau jumelage au redémarrage.
