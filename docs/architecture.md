# Architecture (v0.1)

```text
Navigateur local
  ├─ React / TypeScript / Vite (dev sur 127.0.0.1:5173)
  └─ FastAPI (127.0.0.1:8000, production: sert aussi le build frontend)
        ├─ routes HTTP et frontière Host / Origin / CSRF
        ├─ session de jumelage courte, gardée en mémoire
        ├─ SQLite sous le répertoire de données de l’utilisateur
        └─ Alembic pour les migrations
```

Les responsabilités ciblées sont isolées : `GarminService` (v0.2), normalisation, persistance, analytics, fournisseur IA, puis routes HTTP. En v0.1, seule la persistance des préférences est activée. La démo est produite par `backend/garmin_insight/demo.py` et reste hors de SQLite.

L’application locale FastAPI est la cible fiable. GitHub Pages ne peut pas héberger le backend ou la base SQLite; la publication Pages se limitera au frontend statique et à la démo.
