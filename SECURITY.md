# Sécurité

## Signaler une vulnérabilité

Ne publiez ni identifiants, ni données Garmin, ni preuve d’exploitation dans une issue publique. Utilisez l’option **Signaler une vulnérabilité** de l’onglet Security du dépôt si les rapports privés y sont activés. Sinon, contactez les mainteneurs par un canal privé avant toute divulgation publique. Incluez les étapes de reproduction, l’impact observé et la version concernée, sans donnée personnelle.

## Modèle de déploiement

Garmin Insight est une application locale mono-utilisateur, pas un service multi-utilisateur ou un backend à exposer sur Internet. Le backend écoute sur `127.0.0.1` par défaut. Ne le liez pas à `0.0.0.0` et ne le publiez pas derrière un proxy.

Le code de jumelage est à usage unique et expire après cinq minutes. Les sessions sont en mémoire et expirent après douze heures; les mutations exigent un jeton CSRF. Les contrôles Host, Origin et CSRF complètent CORS, qui ne constitue pas à lui seul une frontière de sécurité.

Les clés Garmin et OpenAI restent dans le coffre-fort du système. Les préférences, métriques, activités, rapports, objectifs et séances planifiées sont stockés localement dans SQLite. Le bouton de suppression efface ces enregistrements et les identifiants conservés par l’application.

OpenAI ne reçoit des indicateurs de période qu’après consentement explicite pour la demande concernée. Ollama est limité à une adresse locale. GitHub Pages sert une démonstration synthétique et ne doit pas être utilisé pour accéder à l’instance locale.

Avant de signaler un problème, retirez les clés, codes de jumelage, cookies, activités et identifiants de vos journaux et captures d’écran. N’ajoutez jamais ces éléments au dépôt.
