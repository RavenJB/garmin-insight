# Architecture

```text
Navigateur local
  ├─ React / TypeScript / Vite (dev sur 127.0.0.1:5173)
  └─ FastAPI (127.0.0.1:8000, production: sert aussi le build frontend)
        ├─ routes HTTP et frontière Host / Origin / CSRF
        ├─ session de jumelage courte, gardée en mémoire
        ├─ GarminService + SDK Python officiel Garmin (échange et appels API)
        ├─ synchroniseur (pagination, validation, normalisation et upsert)
        ├─ SQLite sous le répertoire de données de l’utilisateur
        └─ Alembic pour les migrations
```

`GarminService` encapsule le client officiel et garde le cache bearer dans un répertoire temporaire supprimé après la synchronisation. `sync.py` transforme les champs connus du Swagger vers des tables propres à Garmin Insight; la réponse brute n’est pas enregistrée. Les activités utilisent leur identifiant Garmin unique. Les mesures journalières sont fusionnées champ par champ pour préserver des valeurs locales quand une réponse ultérieure omet une mesure. Les tentatives et erreurs assainies sont enregistrées dans `sync_runs`.

Le premier import couvre 90 jours. Les imports suivants reprennent deux jours avant la dernière synchronisation réussie pour récupérer des données tardives, jusqu’à la date locale choisie dans les préférences. La période manuelle est limitée à 366 jours par demande et les activités sont lues par pages de 99. Le backend vérifie toutes les heures si une synchronisation réussie date de plus de 24 heures; cette tâche ne tourne que pendant que le backend fonctionne. Le bouton des réglages déclenche une synchronisation manuelle en arrière-plan.

La synchronisation actuelle lit les activités résumées, les résumés journaliers v2, les résumés de sommeil et les résumés VFC. Les fenêtres de sommeil sont découpées en intervalles contigus d’au plus 31 jours (différence entre dates), car Garmin renvoie HTTP 400 au-delà. L’application ne stocke que les champs normalisés définis par son modèle; les réponses vides, partielles ou aux formes inconnues ne suppriment aucun historique local. Les échecs par catégorie sont visibles dans l’historique et peuvent être retentés manuellement. La démo reste produite par `backend/garmin_insight/demo.py`, hors des tables Garmin.

L’application locale FastAPI est la cible fiable. GitHub Pages ne peut pas héberger le backend ou la base SQLite; la publication Pages se limitera au frontend statique et à la démo.
