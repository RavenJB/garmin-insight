# Revue de sécurité — préparation v1.0

**Date :** 11 décembre 2026  
**Périmètre :** code du candidat v1.0, contrôles applicatifs locaux, synchronisation, fournisseurs IA, exports, installation et workflows du dépôt.  
**Nature :** revue manuelle ciblée par un seul relecteur, complétée par les tests et audits automatisés locaux.

Le scan Codex Security formel est fixé au commit v0.9 `44a81aa` et a consigné zéro finding reportable avec une couverture partielle. Il ne couvre pas le diff v1.0 non commité. Les changements v1.0 décrits ci-dessous ont été relus et testés localement; une validation automatisée du diff et de la CI reste à faire après autorisation de publication.

## Résultat

Aucune vulnérabilité exploitable n’a été identifiée dans les parcours examinés. Cette revue ne constitue ni un test d’intrusion indépendant ni une garantie d’absence de vulnérabilité. Les tests de CI ne se connectent à aucun compte Garmin ou fournisseur IA réel.

## Parcours examinés

- **Navigateur vers API locale :** FastAPI est lancé sur la boucle locale par les scripts. `backend/garmin_insight/main.py` vérifie `Host` et `Origin`; les routes de données exigent une session jumelée, les mutations vérifient `X-GI-CSRF`. `PairingManager` crée un code aléatoire à usage unique et des sessions temporaires (`security.py`). Les ports personnalisés de validation restent limités à 1024–65535; les hôtes acceptés demeurent `localhost` et `127.0.0.1` (`config.py`). Le prévol Private Network Access n’est pas autorisé.
- **Identifiants Garmin :** la Personal API key est envoyée au backend local via un champ `SecretStr`, puis rangée dans le coffre-fort du système. Le client officiel ne reçoit que l’hôte Garmin attendu; son cache bearer vit dans un répertoire temporaire supprimé après l’opération (`garmin.py`). Les messages d’erreur ne répercutent pas le contenu des réponses du fournisseur.
- **Fournisseurs IA :** l’API OpenAI est fixée à son hôte officiel et les redirections/proxies d’environnement HTTP sont désactivés pour les requêtes (`ai.py`). Ollama n’accepte qu’une URL HTTP de boucle locale. Le résumé OpenAI exige une confirmation par demande; la charge contient les métriques et agrégats sélectionnés, pas l’historique brut ni les identifiants Garmin (`main.py`, `GarminPages.tsx`).
- **Données et exports :** les requêtes de persistance utilisent SQLAlchemy. Les dates, catégories et champs d’entrée sont bornés/validés. L’export CSV neutralise les valeurs interprétables comme formules. Le serveur ne sert que les fichiers frontend résolus sous son répertoire de build (`planning.py`, `main.py`). La route de suppression efface les enregistrements applicatifs et demande au coffre-fort de supprimer les clés.
- **Dépôt public :** `.env` et les bases locales sont ignorés par Git; `.env.example` ne contient que des paramètres de développement. La recherche de formats de clés connue n’a trouvé que deux chaînes OpenAI synthétiques dans des doubles de tests; aucune valeur n’est reproduite ici. La démo Pages utilise des données synthétiques et aucune route de connexion à localhost n’est configurée dans le site publié.

## Vérifications exécutées

- Backend : **74 tests réussis** sous Python 3.13.12; Ruff sans erreur.
- Frontend : **16 tests réussis**; build Vite réussi.
- Smoke test interprocessus : réussi sur Windows avec ports de test séparés alors que l’instance de développement par défaut restait active. Il a vérifié la migration SQLite temporaire, l’API, le refus des hôtes/origines non autorisés et le démarrage Vite.
- Cohérence des versions : Python, backend, `package.json` et `package-lock.json` déclarent tous `1.0.0`.
- Audit local des dépendances : `npm audit --audit-level=high` et `pip-audit --local --skip-editable` n’ont signalé aucune vulnérabilité connue au moment du contrôle.
- Les workflows du commit v0.9 de base ont réussi sous Python 3.12, 3.13 et 3.14, sur Windows/macOS/Linux pour le smoke test, ainsi que pour les tests/build frontend, les audits et le déploiement Pages.

## Limites et suivi

- Le commit v1.0 candidat n’est pas encore poussé : ses nouveaux changements doivent repasser dans GitHub Actions et le déploiement Pages avant une publication stable.
- Aucune validation ne couvre la disponibilité effective d’un compte Personal API, un compte Garmin réel, les permissions de l’appareil, ou les API OpenAI/Ollama réelles.
- Le site GitHub Pages reste une démo publique synthétique. Les règles navigateur PNA/LNA ne permettent pas de promettre une connexion du site public vers le backend local; utilisez l’interface servie par FastAPI.
- Les systèmes, navigateurs, trousseaux système et dépendances restent des composants hors contrôle du projet. Les mises à jour de dépendances nécessitent un nouvel audit.
- Le build frontend avertit que le bundle JavaScript principal dépasse 500 Ko après minification; cela reste une optimisation de performance à suivre, pas un échec du build.
