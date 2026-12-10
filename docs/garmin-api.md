# Garmin Connect Personal API

État vérifié le 10 décembre 2026. **Aucune synchronisation n’est implémentée en v0.1.**

## Accès et auth

Garmin décrit la Personal API comme un accès individuel aux propres données. Elle est destinée aux individus et non aux applications commerciales hébergées pour plusieurs utilisateurs. Garmin Insight est prévu pour que chaque personne exécute sa propre instance et utilise sa propre clé. L’utilisateur crée la clé dans Garmin Connect Web, accepte les conditions, choisit une échéance de 30, 90, 180 jours ou un an, et doit la copier lorsqu’elle s’affiche : Garmin ne la réaffiche pas.

La clé est échangée contre un jeton OAuth 2.0 via l’endpoint officiel de jeton. Le jeton est valable 24 heures ou jusqu’à l’expiration de la clé; les refresh tokens ne sont pas pris en charge. L’application devra obtenir un nouveau jeton avec la clé lorsque nécessaire et gérer un rejet anticipé sans exposer la valeur du jeton.

## Client et disponibilité des champs

Le client Python officiel `garmin-connect-personal-api-python` exige Python 3.12+ et prend en charge les données de sommeil, HRV, Body Battery, fréquence cardiaque quotidienne, activités, VO₂ max, stress et autres ressources avec des wrappers dédiés. Cela ne garantit pas que chaque utilisateur ou appareil aura chaque métrique. Un appel de test réel requiert la clé de l’utilisateur et n’est pas simulé dans v0.1.

Avant la synchro v0.2, vérifier le schéma Swagger pour chaque endpoint et champ utilisés. Les limites de débit et tailles de plage ne sont pas présentées ici comme garanties : respecter les erreurs et en-têtes de réponse que Garmin documente et tester prudemment avec le compte de l’utilisateur.

## Sources primaires

- [FAQ officielle de la Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-faq)
- [Swagger officiel](https://developer.garmin.com/gc-developer-program/personal/swagger-docs)
- [Client Python Garmin officiel](https://github.com/garmin/connect-personal-api-python)
