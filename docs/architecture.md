# Architecture

```text
Navigateur local
  ├─ React / TypeScript / Vite (dev sur 127.0.0.1:5173)
  └─ FastAPI (127.0.0.1:8000, production: sert aussi le build frontend)
        ├─ routes HTTP et frontière Host / Origin / CSRF
        ├─ session de jumelage courte, gardée en mémoire
        ├─ GarminService + SDK Python officiel Garmin (échange et appels API)
        ├─ synchroniseur (pagination, validation, normalisation et upsert)
        ├─ analyse déterministe (repères personnels de récupération)
        ├─ SQLite sous le répertoire de données de l’utilisateur
        └─ Alembic pour les migrations
```

`GarminService` encapsule le client officiel et garde le cache bearer dans un répertoire temporaire supprimé après la synchronisation. `sync.py` transforme les champs connus du Swagger vers des tables propres à Garmin Insight; la réponse brute n’est pas enregistrée. Les activités utilisent leur identifiant Garmin unique. Les mesures journalières sont fusionnées champ par champ pour préserver des valeurs locales quand une réponse ultérieure omet une mesure. Les tentatives et erreurs assainies sont enregistrées dans `sync_runs`.

Le premier import couvre 90 jours. Les imports suivants reprennent deux jours avant la dernière synchronisation réussie pour récupérer des données tardives, jusqu’à la date locale choisie dans les préférences. La période manuelle est limitée à 366 jours par demande et les activités sont lues par pages de 99. Le backend vérifie toutes les heures si une synchronisation réussie date de plus de 24 heures; cette tâche ne tourne que pendant que le backend fonctionne. Le bouton des réglages déclenche une synchronisation manuelle en arrière-plan.

La synchronisation actuelle lit les activités résumées, les résumés journaliers v2, les résumés de sommeil et les résumés VFC. Les fenêtres de sommeil sont découpées en intervalles contigus d’au plus 31 jours (différence entre dates), car Garmin renvoie HTTP 400 au-delà. L’application ne stocke que les champs normalisés définis par son modèle; les réponses vides, partielles ou aux formes inconnues ne suppriment aucun historique local. Les échecs par catégorie sont visibles dans l’historique et peuvent être retentés manuellement. La démo reste produite par `backend/garmin_insight/demo.py`, hors des tables Garmin.

L’application locale FastAPI est la cible fiable. GitHub Pages ne peut pas héberger le backend ou la base SQLite; la publication Pages se limitera au frontend statique et à la démo.

## Analyse v0.3

La page Performance sépare renforcement, vélo et course à partir des activités normalisées. Les regroupements hebdomadaires utilisent la date locale quand elle existe et commencent le lundi. Les résumés de renforcement comptent les séances et durées connues; ils montrent les fréquences cardiaques et calories uniquement lorsqu’elles sont présentes. Une comparaison descriptive des métriques du lendemain après renforcement requiert au moins trois observations dans chaque groupe et ne prétend pas démontrer une causalité. Le vélo utilise distance, durée, vitesse, dénivelé et fréquence cardiaque disponibles; puissance et cadence restent indisponibles si Garmin ne les fournit pas. Les détails de musculation (séries, répétitions, charges et groupes musculaires) ne sont pas inventés.

Le tableau de bord compare les moyennes des métriques journalières et les volumes d’activité à la période immédiatement précédente de même durée. Une comparaison est masquée lorsqu’une des périodes ne contient pas la mesure; les distances agrégées sont masquées si une activité de la période ne possède pas de distance.

`analysis.assess_recovery` compare chaque métrique disponible des sept derniers jours calendaires aux 28 jours précédents de la même base. Un indicateur n’est retenu qu’avec au moins cinq observations de référence, deux observations récentes et une variabilité de référence non nulle. L’écart est normalisé par l’écart-type personnel et plafonné à deux écarts-types pour éviter qu’un seul signal domine. Les directions sont propres aux indicateurs : VFC, sommeil, indice de sommeil et Body Battery plus hauts sont considérés comme favorables; fréquence au repos et stress plus bas comme favorables. Ces règles sont descriptives et ne constituent pas une validation médicale.

L’état et l’indice applicatif sont dérivés de la moyenne des écarts normalisés retenus; en dessous de deux indicateurs, l’analyse renvoie `insufficient_data` et aucun score. Le libellé de confiance correspond au nombre d’indicateurs utilisables (modéré pour deux ou trois, élevé à partir de quatre); ce n’est ni un intervalle statistique ni une probabilité. La route `GET /api/v1/garmin/analysis/recovery` exige la session locale jumelée. Elle ne contacte aucun service externe. Les écrans principaux ne mélangent pas cette réponse ou les enregistrements SQLite avec le jeu de démo synthétique.

`analysis.assess_sleep` calcule, pour les sept derniers jours, la moyenne de chaque champ de sommeil présent. Lorsqu’au moins cinq valeurs de référence permettent une variabilité personnelle, une nuit est signalée si la durée ou le score est à au moins 1,5 écart-type sous la référence ou si un autre champ s’en écarte de 2,5 écarts-types. Ce seuil est un détecteur d’anomalie descriptif, non une catégorie médicale. La route locale `GET /api/v1/garmin/analysis/sleep` est elle aussi jumelée et n’effectue aucun appel externe. Les horaires de coucher et de réveil ne faisant pas partie des enregistrements normalisés, la régularité du sommeil reste explicitement indisponible.
