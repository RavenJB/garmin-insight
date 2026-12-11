# Garmin Insight

**Your personal performance lab.** — votre laboratoire personnel de performance.

Garmin Insight est une application française d’analyse sportive, pensée pour tourner sur votre ordinateur. Elle transforme vos données Garmin locales en tendances et explications vérifiables. La release **v1.0.0** rassemble le wizard, la connexion Garmin Personal API, la synchronisation locale, l’analyse, les rapports, le calendrier, les objectifs, les exports, les options IA facultatives et la démo publique. Les versions **v0.1.0 à v0.9.0** ont livré progressivement ces fonctions; le [journal des modifications](CHANGELOG.md) détaille les étapes et limites de chaque version.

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
- La planification et les objectifs persistants sont disponibles en v0.5.

## v0.4 — Coach local et corrélations

- Pages locales **Coach** et **Corrélations**, avec le renforcement/powerlifting mis en avant, le vélo en complément et la course conservée comme catégorie facultative.
- Synthèses déterministes du dernier jour disponible ou des sept derniers jours calendaires, avec comparaison aux références personnelles disponibles, observations et limites visibles.
- Corrélations Pearson et Spearman sur les paires exactes disponibles. Les coefficients sont masqués sous huit observations; ces associations restent exploratoires et ne démontrent pas de causalité.
- Les données de ces analyses restent dans SQLite et aucun fournisseur externe n’est appelé.
- Fournisseurs OpenAI et Ollama derrière l’abstraction `AIProvider`, configuration du modèle dans Réglages, clé OpenAI dans le coffre-fort du système et modèles Ollama locaux découverts sur localhost; les modèles Ollama Cloud sont exclus.
- Une confirmation distincte est requise pour chaque synthèse OpenAI. Seuls les indicateurs résumés de la période sélectionnée sont transmis; la clé et l’historique brut ne le sont pas. Ollama est limité aux adresses locales.
- Le résumé et les conseils généraux de nutrition/hydratation sont générés. Les observations chiffrées et la suggestion d’entraînement affichées avec le coach IA sont recalculées depuis les mesures locales et les règles déterministes; le modèle ne peut pas les remplacer par des valeurs ou recommandations inventées.
- Les réponses du fournisseur sont structurées et validées; un résumé sans ancrage factuel est remplacé par une synthèse locale. Ollama réessaie une fois si son JSON est invalide. L’IA reste facultative et le moteur déterministe continue sans elle.

Le tableau de bord local permet de choisir une période (7, 30, 90, 183, 365 jours ou dates personnalisées) et la comparer à la période précédente. Les unités choisies dans les préférences sont appliquées aux distances, allures, vitesses et dénivelés. Les vues présentent les champs d’activité réellement enregistrés (durée, fréquence cardiaque, cadence, puissance, effet Garmin, calories et VO₂ max lorsque disponibles) et permettent de comparer des courses de distance proche. L’analyse de récupération compare les 7 derniers jours aux 28 jours personnels précédents; le volume des séances est un contexte séparé, car les champs importés ne fournissent pas une charge Garmin normalisée. L’analyse du sommeil compare les nuits disponibles à l’historique personnel et signale les écarts atypiques. Ces analyses descriptives ne sont pas des avis médicaux; les mesures manquantes ne sont pas complétées. La synchronisation v0.2 a été vérifiée contre la Personal API depuis une instance locale; les tests CI utilisent des réponses synthétiques et ne requièrent pas d’identifiants.

## v0.5 — Planification et exports locaux

- Rapports hebdomadaires sauvegardés et consultables, avec volumes de renforcement prioritaires, vélo, course, sommeil et VFC lorsque ces champs sont disponibles.
- Objectifs persistants pour les séances de renforcement, vélo ou course, la distance de course et le sommeil. Une mesure absente est affichée comme indisponible plutôt que comme zéro. L’historique de progression est consultable.
- Calendrier avec distinction visuelle et données séparées entre séances Garmin réalisées et séances planifiées localement.
- Exports CSV/JSON des catégories choisies et d’une plage de dates; le CSV neutralise les valeurs pouvant être interprétées comme des formules.
- Estimations de course indicatives selon le modèle de Riegel (exposant 1,06), sur activités de course récentes et avec des seuils de données explicités. La projection ne constitue pas une garantie de performance.
- Données, objectifs, calendrier, rapports et exports restent sur la machine. Le rapport courant est conservé dans SQLite à sa génération.
- La régularité du sommeil reste une cible non calculable avec les champs actuellement stockés; séries, répétitions et poids de musculation ne sont pas extrapolés des séances Garmin.

## v0.6 — Fiabilité d’installation et sécurité

- Scripts reproductibles pour Windows, macOS et Linux avec contrôle des versions Python, Node.js et npm.
- Le démarrage Windows évite un second backend sur le même port, reconnaît l’instance Vite du projet et arrête le frontend lancé quand le backend s’arrête.
- GitHub Pages lance aussi les tests frontend avant le déploiement; la CI vérifie la syntaxe des scripts shell.
- La politique de sécurité décrit le fonctionnement v0.6 et les canaux de signalement adaptés au dépôt public.

## v0.7 — Vérifications de sécurité et démarrage local

- L’origine de développement Vite est validée comme une origine HTTP explicite de boucle locale; les hôtes distants, chemins, identifiants intégrés et paramètres sont refusés.
- Tests ciblés sur l’expiration et l’usage unique du jumelage, les sessions, la validation de configuration et les prévols CORS/PNA. Le backend ne donne pas l’autorisation Private Network Access; le prévol est refusé.
- Le smoke test démarre FastAPI avec une base éphémère, applique les migrations, lance Vite et vérifie health, configuration, démo et refus de requêtes non autorisées. Les journaux du backend sont supprimés pour ne pas exposer le code de jumelage.
- GitHub Actions exécute ce smoke test et audite les dépendances Python et frontend sur les changements et chaque semaine.
- Le périmètre et les limites de la revue sécurité sont consignés dans `docs/audit-securite-v0.7.md`.

## v0.8 — Compatibilité multiplateforme et dépendances

- Le smoke test démarre FastAPI et Vite sur Windows, macOS et Linux dans la CI, avec une base SQLite temporaire supprimée à la fin.
- La dépendance de test pytest passe à 9.0.3 minimum; l’audit GitHub Python ignore explicitement le paquet local editable et analyse les autres paquets installés.
- Les versions affichées et déclarées du projet passent à 0.8.0.

## v0.9 — Tests UI et dépannage

- Tests JSDOM du parcours wizard et du consentement explicite avant transmission de la clé à Garmin.
- Messages corrigés pour refléter les fonctions IA déjà disponibles dans Réglages.
- Guide FAQ/dépannage pour les erreurs de jumelage, de synchronisation Garmin, d’installation Ollama et les limites de GitHub Pages.

## v1.0 — Première version stable

- Les versions du backend Python, du frontend et des paquets déclarés sont vérifiées ensemble en CI.
- Le smoke test local accepte des ports personnalisés pour vérifier une installation sans arrêter une instance déjà lancée.
- Les workflows valident tests backend sur Python 3.12–3.14, tests et build frontend, démarrage interprocessus sur Windows/macOS/Linux, audit de dépendances et déploiement de la démo Pages.
- L’installation et les analyses personnelles restent locales. La CI n’utilise aucun compte Garmin réel; la présence et les champs disponibles dépendent toujours du compte et de l’appareil.
- GitHub Pages sert une démo synthétique; les règles de navigateur PNA/LNA ne permettent pas de promettre une connexion stable du site public au backend local.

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

## macOS et Linux

Prérequis : Python 3.12+, Node.js 20.19+ ou 22.12+ et npm 10+.

```bash
git clone https://github.com/RavenJB/garmin-insight.git
cd garmin-insight
bash scripts/install.sh
bash scripts/dev.sh
```

Le code de jumelage s’affiche dans le terminal. Gardez-le privé et saisissez-le seulement dans l’interface locale.

## Données et vie privée

- L’API locale écoute sur l’interface de boucle locale. Ne la publiez pas sur un réseau.
- La démo utilise un jeu synthétique fixe et ne l’écrit pas dans SQLite.
- Les clés Garmin et OpenAI restent dans le coffre-fort du système; aucune clé n’est renvoyée par l’API de configuration. Le jumelage est un secret local à usage unique; le cookie de session est HTTP-only et expire après 12 heures.
- Aucun indicateur Garmin n’est envoyé à OpenAI sans confirmation sur la synthèse concernée. Les modèles Ollama sont limités à `localhost`; la configuration n’accepte pas d’hôte distant.
- Les préférences sont stockées dans `%LOCALAPPDATA%\GarminInsight\garmin-insight.sqlite3` sous Windows, ou dans `$XDG_DATA_HOME/garmin-insight/` sous Linux/macOS.
- La page GitHub Pages est une vitrine et une démo statique; elle n’accède pas à votre backend local. Les navigateurs récents peuvent soumettre l’accès à `localhost` à une permission réseau locale. Le produit ne contourne pas cette protection; le mode local servi par FastAPI reste le parcours fiable.

Consultez [l’architecture](docs/architecture.md), [la sécurité](docs/securite.md), la [revue de sécurité v1.0](docs/audit-securite-v1.0.md), [l’API Garmin](docs/garmin-api.md), [l’installation](docs/installation.md), la [FAQ et le dépannage](docs/faq.md) et le [journal des versions](CHANGELOG.md).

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
