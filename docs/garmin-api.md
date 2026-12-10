# Garmin Connect Personal API

État documentaire vérifié le **10 décembre 2026** à partir de la FAQ Garmin, du Swagger Personal API et du client Python publié par Garmin. Cette page décrit le contrat public disponible; elle ne garantit pas la présence d’une mesure dans chaque compte ou appareil.

L’implémentation v0.2 teste la clé Personal API localement, la stocke dans le coffre-fort système et synchronise les activités résumées, les résumés journaliers v2, le sommeil et la VFC dans le modèle local normalisé. L’accès réel à un compte n’est pas validé dans la CI; chaque propriétaire doit confirmer le fonctionnement de sa clé depuis son instance locale.

## Accès et limites d’utilisation

La Personal API est destinée à une personne qui accède à ses propres données Garmin Connect. Garmin indique qu’elle n’est pas destinée aux applications commerciales hébergeant plusieurs utilisateurs. Garmin Insight doit donc rester une application installée localement par chaque personne, avec sa propre clé. Le programme Garmin Connect Developer Program est le parcours distinct pour les organisations qui construisent des intégrations multi-utilisateurs.

Pour obtenir une clé, l’utilisateur se connecte à Garmin Connect Web, ouvre la page Personal API Key, crée une clé, accepte les conditions, choisit une expiration, puis copie la clé affichée une seule fois. Les durées proposées par Garmin sont 30, 90, 180 jours ou un an. L’utilisateur peut consulter le statut et l’échéance dans Garmin Connect Web et supprimer la clé à tout moment. Sa suppression invalide aussi les jetons qui en proviennent.

La FAQ publique décrit ce parcours mais ne précise pas d’étape d’approbation préalable. Elle n’énumère pas non plus de scopes OAuth choisis par l’utilisateur : ne pas inventer de permissions ou de capacités garanties au-delà des endpoints documentés. La création effective d’une clé et l’accès aux données devront être vérifiés avec le compte de l’utilisateur. L’acceptation des conditions Garmin reste nécessaire.

## Authentification documentée

La clé Personal API n’est pas envoyée directement aux endpoints de données. Elle est échangée contre un jeton bearer OAuth 2.0 :

```http
POST https://personal.connectapi.garmin.com/personalapitoken-service/personal-api/personal-api-key/token
Authorization: ApiKey <clé-personnelle>
```

La FAQ donne cette requête comme exemple cURL, sans corps. Le client Python officiel lit le JWT en texte brut dans la réponse et envoie ensuite `Authorization: Bearer <jeton>` aux endpoints de données.

Garmin indique que le jeton est valable 24 heures ou jusqu’à l’expiration de la clé si celle-ci survient avant. Les refresh tokens ne sont pas pris en charge : il faut rééchanger la clé afin d’obtenir un nouveau jeton. L’expiration `exp` du JWT peut servir à anticiper le renouvellement, mais l’API peut aussi refuser un jeton révoqué. Après un refus d’authentification, l’application doit renouveler le jeton avec la clé, puis retenter la requête de façon bornée; elle ne doit pas boucler indéfiniment.

## Endpoints disponibles dans le Swagger

Le Swagger Garmin présente notamment ces ressources. Les chemins ci-dessous sont des chemins relatifs à `https://personal.connectapi.garmin.com` :

| Domaine | Endpoint documenté | Utilisation prévue dans Garmin Insight |
| --- | --- | --- |
| Activités | `GET /activitylist-service/activities/search/activities` | Recherche paginée des activités, filtres de dates et types selon le Swagger |
| Activités | `GET /activity-service/activity/{activityId}` | Détails d’une activité |
| Activités | `GET /download-service/files/activity/{activityId}` | Téléchargement du fichier original d’activité |
| Activités | `GET /wellnessactivity-service/activity/summary/range/{fromDate}/{untilDate}` | Résumés d’activité sur une période |
| Sommeil | `GET /sleep-service/sleep/dailySleep` | Données de sommeil d’une journée |
| Sommeil | `GET /sleep-service/sleep/dailySleepSummariesByDate` | Résumés de sommeil par période |
| VFC | `GET /hrv-service/hrv/{calendarDate}` | Données HRV d’une journée |
| VFC | `GET /hrv-service/hrv/daily/{fromDate}/{toDate}` | Résumés HRV par période |
| Body Battery | `GET /wellness-service/wellness/bodyBattery/reports/daily` | Rapports journaliers Body Battery |
| Fréquence cardiaque | `GET /wellness-service/wellness/dailyHeartRate` | Données journalières de fréquence cardiaque |
| Stress | `GET /usersummary-service/stats/stress/daily/{startDate}/{endDate}` | Statistiques journalières de stress |
| VO₂ max | `GET /metrics-service/metrics/maxmet/daily/{startDate}/{endDate}` | Données VO₂ max disponibles |
| Profil | `GET /userprofile-service/userprofile/settings` | Réglages du profil utilisateur |

Le Swagger contient d’autres domaines et schémas, par exemple hydratation, poids, pas, nutrition et santé féminine. La présence d’un endpoint ne prouve pas qu’une donnée est activée pour un compte, un appareil ou une période. Les champs et unités doivent être pris dans les schémas Swagger et normalisés à partir de réponses réelles expurgées de toute donnée personnelle; aucun champ absent ne doit être fabriqué.

La spécification actuelle ne documente pas de garantie de quota, de pagination maximale commune, ni de politique complète de réessai. Le service doit donc respecter les codes HTTP reçus, éviter les synchronisations agressives, borner les plages demandées, enregistrer les résultats partiels et ne pas remplacer un enregistrement local valide par une réponse incomplète.

## Client Python officiel

Garmin publie `garmin-connect-personal-api-python`, sous licence Apache-2.0. Le dépôt marque encore le projet comme **Beta** dans son `pyproject.toml`; le tag `1.0.0` ne doit donc pas être interprété comme une garantie de stabilité du service Garmin. La version principale du client exige Python `>=3.12`, déclare `requests>=2.31,<3` et classe Python 3.12, 3.13 et 3.14 comme versions prises en charge. Cela correspond au plancher Python du backend Garmin Insight.

Le client sépare `PersonalApiAuthenticator` et `GarminPersonalApiClient`, fournit une authentification par clé et des wrappers pour les activités, le sommeil, la HRV, les résumés journaliers, le stress, Body Battery, la fréquence cardiaque et VO₂ max. Il propose également un `get()` générique pour les endpoints GET documentés mais sans wrapper. Ses wrappers peuvent évoluer ou prendre du retard sur le Swagger; garder la validation et la normalisation propres à Garmin Insight derrière `GarminService`.

Le cache de jeton du client officiel est un fichier JSON local en clair. Sur POSIX, le client le crée avec des permissions `0600`; il avertit si un fichier existant est lisible par d’autres. Cette vérification n’est pas effectuée sous Windows. Garmin Insight lance l’échange dans un répertoire temporaire privé sous son dossier local de données, puis supprime le cache du SDK à la fin de la vérification. La clé Personal API est stockée via la bibliothèque `keyring` dans le coffre-fort du système d’exploitation (Windows Credential Manager sur Windows), séparément de SQLite. Garmin Insight ne renvoie jamais la clé ou le jeton au frontend et évite les secrets dans les logs. La clé ne doit pas être passée en argument de ligne de commande, où elle pourrait apparaître dans l’historique ou la liste des processus.

Le paquet est une dépendance tierce, maintenue par Garmin mais livrée sous forme de client Python. Épingler une plage de versions, examiner les changements lors des mises à jour et tester l’adaptateur avec des réponses synthétiques. Ne pas appeler de requête Garmin pendant les tests automatisés.

## Décisions d’intégration v0.2

1. Utiliser uniquement la Personal API et le client Python officiel; ne pas automatiser la connexion web Garmin, utiliser des endpoints privés ou scraper le site.
2. Garder l’échange de clé, le jeton et toutes les requêtes dans le backend local. Ne jamais renvoyer la clé ou le bearer token aux routes frontend.
3. Persister la clé dans le coffre-fort du système d’exploitation, séparée des préférences SQLite, sans la journaliser. Effacer la clé et les historiques de synchronisation lors de la suppression locale complète; supprimer le cache de jeton temporaire à la fin de chaque échange.
4. Définir les DTO internes propres à Garmin Insight à partir des modèles du Swagger. Traiter les champs optionnels comme absents et ignorer prudemment les champs inconnus.
5. Synchroniser par fenêtres de dates bornées, dédupliquer avec les identifiants Garmin lorsque présents, enregistrer chaque tentative et ne remplacer les données valides qu’après validation de la réponse.
6. Gérer explicitement les erreurs d’authentification, délais réseau, réponses partielles et limitations de débit sans multiplier les appels.
7. Demander une clé réelle uniquement dans le wizard local. La synchronisation a été vérifiée depuis une instance locale; l’environnement CI reste sans identifiants et s’appuie sur des réponses synthétiques.

## Synchronisation livrée dans le premier incrément

- L’API officielle et le client Garmin publient une recherche paginée d’activités; l’import utilise `start`, `limit=99`, `startDate` et `endDate`. Chaque activité est dédupliquée avec `activityId`.
- Les dates de résumé journalier v2, sommeil et VFC sont chargées via les wrappers du client officiel. Les noms de champs normalisés sont issus des schémas `SummarizedActivityDTO`, `UserDailySummaryV2DTO`, `DailySleepDTO` et `HrvSummaryDTO` du Swagger. Les appels sommeil sont découpés en fenêtres contiguës, avec un écart maximal de 31 jours entre début et fin : des essais sur le compte local ont renvoyé HTTP 400 pour une fenêtre plus longue et réussi avec cette limite.
- Le premier import porte sur 90 jours; les suivants reprennent deux jours avant la dernière synchronisation réussie. Les plages manuelles sont limitées à 366 jours par l’application.
- Chaque mesure n’est enregistrée que si son champ connu est numérique et fini ou si son statut est une chaîne attendue. Une réponse vide ou partielle n’efface aucune donnée déjà stockée.
- Les imports peuvent être déclenchés manuellement. Pendant que FastAPI tourne, une vérification horaire lance une synchronisation si la dernière tentative terminale date d’au moins 24 h; un arrêt de l’ordinateur suspend le travail. Les tentatives interrompues sont marquées échouées après deux heures.
- Les erreurs sont résumées par catégorie sans texte de réponse Garmin ni donnée de secret. Les refus `400`/`401`/`403`, la validation de compte `412`, les limites `429` et les délais réseau ont des messages dédiés. Les nouveaux essais automatiques sont espacés d’au moins 24 h; le bouton permet un nouvel essai manuel immédiat.
- SQLite garde seulement les champs normalisés et l’historique de synchronisation. Le cache bearer du SDK est temporaire et supprimé à la fermeture de chaque synchronisation.

## Sources primaires

- [FAQ officielle Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-faq) — usage personnel, création et révocation de clé, durée des jetons et absence de refresh token.
- [Swagger officiel Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/swagger-docs) — API affichée en version 1.0.0, format OpenAPI 3 et inventaire des endpoints/schémas.
- [Client Python officiel Garmin — README](https://github.com/garmin/connect-personal-api-python/blob/main/README.md) — installation, authentificateur, cache, wrappers et limites de la bibliothèque.
- [Client Python officiel Garmin — pyproject.toml](https://github.com/garmin/connect-personal-api-python/blob/main/pyproject.toml) — métadonnées de compatibilité et dépendances.
- [Authentificateur officiel](https://github.com/garmin/connect-personal-api-python/blob/main/src/garmin_personal_api/auth.py) et [constantes d’API](https://github.com/garmin/connect-personal-api-python/blob/main/src/garmin_personal_api/constants.py) — chemin du jeton, URL de base et comportement de cache.
- [Client officiel](https://github.com/garmin/connect-personal-api-python/blob/main/src/garmin_personal_api/client.py) — authentification bearer et méthodes de données.
