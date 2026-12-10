# Garmin Insight

**Your personal performance lab.** — votre laboratoire personnel de performance.

Garmin Insight est une application française d’analyse sportive, pensée pour tourner sur votre ordinateur. Elle vise à transformer vos données Garmin en tendances et explications faciles à vérifier. La release **v0.1.0** fournit le wizard local, les préférences et la démo synthétique. La release **v0.2.0** ajoute la connexion locale à la Personal API, la synchronisation des activités et métriques, et leur stockage normalisé dans SQLite. La release **v0.3.0** ajoute l’analyse locale du tableau de bord, du sommeil, de la récupération, de la course, du vélo et du renforcement musculaire.

## Fonctionnalités de v0.1

- Assistant de premier lancement et réglages locaux.
- Démo synthétique, identifiée comme telle et séparée des données réelles.
- API FastAPI liée par défaut à `127.0.0.1`.
- Base SQLite locale avec migrations Alembic.
- Jumelage local temporaire, validation Host/Origin et protection CSRF.
- Dashboard de démonstration adaptatif.

## v0.2 — Synchronisation Garmin

- Clé Personal API stockée dans le coffre-fort du système, jamais dans SQLite ou le frontend.
- Synchronisation manuelle et automatique lorsque le backend local fonctionne; premier import de 90 jours, puis fenêtre incrémentale avec chevauchement de deux jours.
- Import des activités, résumés journaliers, sommeil et VFC. Les résultats partiels ne suppriment pas les mesures locales déjà validées.
- Historique des synchronisations, contrôle manuel depuis le tableau ou les réglages, vérification quotidienne pendant que le backend tourne et protection contre les doublons.

## v0.3 — Analyses locales

- Vue d’ensemble, sommeil, récupération, activités et performance alimentés par les enregistrements synchronisés localement.
- La page Performance donne la priorité au renforcement et au vélo, avec une section course disponible même sans activité importée. Les détails absents des réponses Garmin ne sont pas reconstitués.
- Analyses déterministes fondées sur les repères personnels, comparaisons à période équivalente, indicateurs, fenêtres d’observation et données insuffisantes explicitement signalés.
- Les corrélations, le coach IA, les rapports, les objectifs persistants et le calendrier restent des écrans de démonstration planifiés pour les versions suivantes.

Le tableau de bord local permet de choisir une période (7, 30, 90, 183, 365 jours ou dates personnalisées) et la comparer à la période précédente. Les unités choisies dans les préférences sont appliquées aux distances, allures, vitesses et dénivelés. Les vues présentent les champs d’activité réellement enregistrés (durée, fréquence cardiaque, cadence, puissance, effet Garmin, calories et VO₂ max lorsque disponibles) et permettent de comparer des courses de distance proche. L’analyse de récupération compare les 7 derniers jours aux 28 jours personnels précédents; le volume des séances est un contexte séparé, car les champs importés ne fournissent pas une charge Garmin normalisée. L’analyse du sommeil compare les nuits disponibles à l’historique personnel et signale les écarts atypiques. Ces analyses descriptives ne sont pas des avis médicaux; les mesures manquantes ne sont pas complétées. La synchronisation v0.2 a été vérifiée contre la Personal API depuis une instance locale; les tests CI utilisent des réponses synthétiques et ne requièrent pas d’identifiants.

## Démarrage rapide (Windows)

Prérequis : Python 3.12+, Node.js 20.19+ ou 22.12+ et npm 10+.

```powershell
git clone https://github.com/RavenJB/garmin-insight.git
cd garmin-insight
./scripts/install.ps1
./scripts/dev.ps1
```

Le terminal du backend affiche un code de jumelage à usage unique, valable cinq minutes. Saisissez-le dans l’écran de configuration local. Pour consulter la démonstration sans enregistrer de préférences, choisissez **Explorer la démo**.

Pour une installation de développement manuelle :

```powershell
py -3.12 -m venv .venv
./.venv/Scripts/Activate.ps1
python -m pip install -e ".[dev]"
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Dans un second terminal à la racine :

```powershell
./.venv/Scripts/Activate.ps1
$env:GARMIN_INSIGHT_DEV_ORIGIN = "http://127.0.0.1:5173"
python -m uvicorn backend.garmin_insight.main:app --host 127.0.0.1 --port 8000
```

## Données et vie privée

- L’API locale écoute sur l’interface de boucle locale. Ne la publiez pas sur un réseau.
- La démo utilise un jeu synthétique fixe et ne l’écrit pas dans SQLite.
- v0.1 ne demande ni ne stocke de clé Garmin ou IA. Le jumelage est un secret local à usage unique; le cookie de session est HTTP-only et expire après 12 heures.
- Les préférences sont stockées dans `%LOCALAPPDATA%\GarminInsight\garmin-insight.sqlite3` sous Windows, ou dans `$XDG_DATA_HOME/garmin-insight/` sous Linux/macOS.
- La page GitHub Pages est une vitrine et une démo statique; elle n’accède pas à votre backend local. Les navigateurs récents peuvent soumettre l’accès à `localhost` à une permission réseau locale. Le produit ne contourne pas cette protection; le mode local servi par FastAPI reste le parcours fiable.

Consultez [l’architecture](docs/architecture.md), [la sécurité](docs/securite.md), [l’API Garmin](docs/garmin-api.md), [l’installation](docs/installation.md) et le [journal des versions](CHANGELOG.md).

## Développement

```powershell
python -m pytest
ruff check .
cd frontend
npm ci
npm run test
npm run build
```

## Licence et marque

Le code est distribué sous licence MIT. Garmin et Garmin Connect sont des marques de Garmin Ltd. Garmin Insight est un projet indépendant et n’est ni affilié à Garmin ni approuvé par Garmin.
