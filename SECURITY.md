# Sécurité

## Signaler une vulnérabilité

Ne publiez ni identifiants, ni données Garmin, ni preuve d’exploitation dans une issue publique. Utilisez l’option **Signaler une vulnérabilité** de l’onglet Security du dépôt si les rapports privés y sont activés. Sinon, contactez les mainteneurs par un canal privé avant toute divulgation publique. Incluez les étapes de reproduction, l’impact observé et la version concernée, sans donnée personnelle.

## Modèle de déploiement

Garmin Insight est une application locale mono-utilisateur, pas un service multi-utilisateur ou un backend à exposer sur Internet. Le backend écoute sur `127.0.0.1` par défaut. Ne le liez pas à `0.0.0.0` et ne le publiez pas derrière un proxy.

Le code de jumelage est à usage unique et expire après cinq minutes. Les sessions sont en mémoire et expirent après douze heures; les mutations exigent un jeton CSRF. Les contrôles Host, Origin et CSRF complètent CORS, qui ne constitue pas à lui seul une frontière de sécurité.

Les clés Garmin et OpenAI restent dans le coffre-fort du système. Les préférences, métriques, activités, rapports, objectifs et séances planifiées sont stockés localement dans SQLite. Le bouton de suppression efface ces enregistrements et les identifiants conservés par l’application.

OpenAI ne reçoit des indicateurs de période qu’après consentement explicite pour la demande concernée. Ollama est limité à une adresse locale. GitHub Pages sert une démonstration synthétique et ne doit pas être utilisé pour accéder à l’instance locale.

La configuration `GARMIN_INSIGHT_DEV_ORIGIN` est réservée à l’interface de développement et n’accepte qu’une URL HTTP explicite sur `localhost`, `127.0.0.0/8` ou `::1`. Le backend n’accorde pas l’en-tête `Access-Control-Allow-Private-Network`; le middleware CORS rejette le prévol PNA observé en test. Une autorisation de navigateur ne doit pas être contournée.

## Contrôles automatisés

La CI teste notamment l’expiration du jumelage et des sessions, l’origine de développement, des prévols CORS/PNA, ainsi que le démarrage de FastAPI et Vite avec une base de test temporaire sur Windows, macOS et Linux. Elle audite les dépendances Python et tout l’arbre npm, y compris les outils de développement. Le rapport ciblé des contrôles v0.7 est dans [`docs/audit-securite-v0.7.md`](docs/audit-securite-v0.7.md); la revue de préparation v1.0 et ses limites sont dans [`docs/audit-securite-v1.0.md`](docs/audit-securite-v1.0.md).

Ces contrôles ne constituent pas un test d’intrusion indépendant. Ils n’évaluent pas les vulnérabilités du système d’exploitation, du navigateur, du trousseau de mots de passe, du service Garmin ou d’Ollama; aucun compte réel n’est utilisé par la suite automatisée.

Avant de signaler un problème, retirez les clés, codes de jumelage, cookies, activités et identifiants de vos journaux et captures d’écran. N’ajoutez jamais ces éléments au dépôt.
