# Journal des modifications

## [1.0.0] — 2026-12-11

### Version stable

- Synchronisation des versions backend, frontend et fichiers de verrouillage; une vérification dédiée échoue en CI si elles divergent.
- Smoke test local configurable par variables d’environnement pour utiliser des ports distincts lorsqu’une instance de développement occupe les ports par défaut.
- Documentation de lancement, de sécurité, de compatibilité Garmin, de confidentialité et des limites du mode GitHub Pages consolidée pour la première version stable.
- Les workflows v0.9 sur le commit de base ont tous réussi : tests Python 3.12/3.13/3.14, tests/build frontend, smoke Windows/macOS/Linux, audits de dépendances et publication de la démo Pages.

### Limites connues

- Les tests automatisés n’utilisent pas de compte Garmin réel ni d’identifiants. Chaque utilisateur vérifie son accès Personal API et les champs disponibles sur son appareil.
- GitHub Pages contient uniquement des données synthétiques et ne se connecte pas au backend personnel local; la protection PNA/LNA des navigateurs peut empêcher ce type de liaison.
- Les champs de musculation dépendent des résumés fournis par Garmin; séries, répétitions, charges levées et groupes musculaires ne sont pas inventés.
- Les recommandations sont des analyses générales, pas des conseils médicaux. Les sorties IA OpenAI impliquent un transfert minimal de données après consentement par requête.

## [0.9.0] — 2026-12-11

### Ajouté

- Tests d’interface React pour les premières étapes de l’assistant : vérification d’environnement, code de jumelage expiré, consentement Garmin, effacement du champ de clé après validation et passage sans connexion Garmin.
- FAQ et guide de dépannage français couvrant le jumelage, la synchronisation, les limitations de données, Ollama/OpenAI, GitHub Pages et la suppression locale.
- Audit npm étendu aux dépendances de développement ajoutées aux tests UI.

### Corrigé

- Le récapitulatif du wizard indique désormais que l’IA se configure dans Réglages, au lieu de la présenter comme une fonction « à venir ».
- Vitest inclut aussi les tests d’interface `.test.tsx` avec JSDOM.

### Limites connues

- Les tests du wizard simulent les réponses réseau; le smoke test v0.8 couvre le vrai démarrage local, mais aucun navigateur réel ni compte Garmin n’est utilisé en CI.
- Le smoke test GitHub Pages et le parcours Garmin réel doivent encore être revérifiés dans la validation finale v1.0.

## [0.8.0] — 2026-12-11

### Ajouté

- Smoke test de démarrage réel exécuté sur Windows, macOS et Linux par la CI, avec données jetables.
- Vérification de l’installation et du démarrage sur les trois systèmes en plus des tests unitaires existants.

### Sécurité et maintenance

- Dépendance de développement pytest relevée à 9.0.3 minimum après détection de PYSEC-2026-1845 dans pytest 8.4.2.
- `pip-audit` ignore explicitement le paquet du dépôt en installation editable, met à jour pip avant le scan et audite l’environnement Python installé.
- Les versions du frontend et du backend passent à 0.8.0.

### Limites connues

- La CI multiplaforme valide les services locaux et l’environnement de démonstration; elle ne connecte pas de compte Garmin réel.
- Les statuts des workflows GitHub 0.8 ne seront connus qu’après publication du commit.

## [0.7.0] — 2026-12-11

### Ajouté

- Smoke test de démarrage réel FastAPI + Vite avec migration sur SQLite temporaire et vérification des frontières Host/Origin/session/démo.
- Lancement Windows démarre Vite via Node directement, avec port strict, afin de garder le processus serveur lié au cycle de vie du script.
- Tests ciblés sur l’expiration des codes de jumelage et sessions, l’origine Vite limitée à la boucle locale et les prévols CORS avec demande PNA.
- Audit automatisé des dépendances Python et frontend sur les PR, push et exécution hebdomadaire.
- Revue de sécurité documentée avec périmètre, contrôles vérifiés et limites clairement indiquées.

### Durcissement

- `GARMIN_INSIGHT_DEV_ORIGIN` rejette désormais les domaines distants, les URLs ambiguës et les ports implicites.
- L’application ne répond pas avec `Access-Control-Allow-Private-Network`.

### Limites connues

- La revue ne remplace pas un test d’intrusion indépendant; le smoke test n’utilise ni compte Garmin ni données personnelles.
- La démo GitHub Pages reste statique et synthétique; les navigateurs peuvent bloquer sa connexion à localhost selon leurs règles PNA et de contexte sécurisé.

## [0.6.0] — 2026-12-11

### Ajouté

- Scripts d’installation et de lancement pour macOS et Linux, en complément des scripts Windows.
- Vérifications plus explicites des prérequis et démarrage Windows qui évite les instances Vite dupliquées et nettoie le serveur web lancé par le script.
- Documentation de sécurité mise à jour pour refléter les identifiants Garmin/IA, les données locales et les fonctions réellement livrées.
- Déploiement Pages conditionné aux tests frontend et vérification de syntaxe des scripts shell en CI.
- Démo synthétique recentrée sur le renforcement/powerlifting, avec le vélo et la course en compléments; dates et calendrier de démonstration relatifs.

### Limites connues

- GitHub Pages reste une démo statique synthétique; les données privées nécessitent l’application locale.
- Les workflows GitHub vérifient les tests et le build, mais ne peuvent pas valider une connexion Garmin réelle sans compte utilisateur.

## [0.5.0] — 2026-12-11

### Ajouté

- Rapports hebdomadaires locaux avec volume des séances de renforcement, vélo et course, indicateurs de sommeil/VFC disponibles, évolution et limites explicites; historique sauvegardé dans SQLite.
- Objectifs persistants pour la fréquence du renforcement, du vélo et de la course, la distance de course, le sommeil et des temps cibles indicatifs; progression hebdomadaire et historique.
- Calendrier local séparant clairement les activités Garmin terminées des séances planifiées par l’utilisateur.
- Export CSV et JSON, filtrable par dates et catégories, généré uniquement depuis la base locale.
- Estimations de course 5 km, 10 km et semi-marathon basées sur le modèle de Riegel et uniquement lorsque l’historique récent est suffisant.
- Migration Alembic `0004_reports_goals_calendar` pour les objectifs, séances planifiées et rapports.
- Protection des exports CSV contre l’injection de formules dans un tableur.

### Limites connues

- Garmin ne fournit pas toujours des détails de force, séries, répétitions ou charges soulevées; l’application n’en invente pas. Les objectifs de régularité du sommeil restent indisponibles tant que l’heure de coucher et de réveil ne sont pas stockées.
- Les prédictions sont des projections indicatives de course (formule de Riegel), pas des résultats garantis; aucune prédiction n’est calculée avec un échantillon insuffisant.
- Les tests automatiques utilisent des données synthétiques; aucune donnée de compte n’est exportée ou transmise.

## [0.4.0] — 2026-12-11

### Ajouté

- Coach déterministe local : synthèses du jour et de la semaine, priorité au renforcement et limites explicites sur les données powerlifting non fournies par Garmin.
- Corrélations Pearson et Spearman avec paires réelles, période et nombre d’observations; coefficients masqués sous huit paires.
- Abstraction `AIProvider` avec OpenAI Responses et Ollama Chat en sortie JSON structurée, et validation stricte des réponses.
- Configuration du fournisseur et du modèle dans Réglages; clé OpenAI conservée dans le coffre-fort système et jamais renvoyée à l’interface.
- Consentement explicite par synthèse avant tout transfert des indicateurs de période à OpenAI; Ollama est restreint à localhost. Suppression locale efface aussi la clé IA.
- Les observations chiffrées et suggestions d’entraînement affichées avec le coach IA sont recalculées depuis les données et règles locales, pas inventées par le modèle.
- Un résumé IA trop court, non ancré dans les mesures ou contenant des affirmations non étayées est remplacé par une synthèse locale factuelle.
- Ollama réessaie une fois avec une consigne concise si la première réponse ne respecte pas le schéma.
- L’IA reste facultative; le moteur déterministe continue sans fournisseur.

### Limites connues de cette tranche

- Les appels réels aux fournisseurs dépendent d’une clé OpenAI valide ou d’une installation Ollama et d’un modèle local. Les tests utilisent des réponses simulées et n’envoient aucune donnée personnelle.
- Le résumé et les conseils généraux de nutrition/hydratation restent génératifs et doivent être vérifiés. Ils ne constituent pas un avis médical et ne doivent pas inférer de gains, de progression ou de fatigue du système nerveux central.
- La validation en direct dépend du fournisseur configuré par l’utilisateur; les tests automatisés n’envoient aucune donnée Garmin.

## [0.3.0] — 2026-12-10

### Ajouté

- Les vues Vue d’ensemble, Sommeil, Récupération, Activités et Performance utilisent les données synchronisées locales lorsqu’un compte Garmin est connecté.
- État de la source explicite : données Garmin locales ou démo synthétique; une erreur de lecture Garmin ne déclenche pas de repli sur la démo.
- Dates de démonstration relatives à la date courante pour garder le scénario utile après la publication.
- Tableau de bord filtrable sur 7, 30, 90, 183 ou 365 jours, ou sur une période personnalisée, avec comparaison à la période précédente et date de la dernière synchronisation réussie.
- Affichage des métriques réellement stockées, avec indisponibilités conservées, tableaux d’activités, durées et phases de sommeil et volume hebdomadaire de course.
- Comparaison de séances de course à distance proche, avec une tolérance explicite de ±10 % et sans inclure les séances sans allure mesurée.
- Vue Performance centrée sur la discipline principale de l’utilisateur : fréquence et durée hebdomadaires de renforcement, cardio et calories mesurés, dernières séances et comparaison descriptive des métriques de récupération après renforcement.
- Analyse vélo dédiée avec distance hebdomadaire, vitesse agrégée sur les seules sorties possédant durée et distance, dénivelé et cardio disponibles; puissance et cadence restent absentes lorsqu’elles ne sont pas importées.
- Les sections course restent fonctionnelles sans historique et affichent un état vide explicite.
- Respect du choix d’unités km/miles dans les distances, allures, vitesses et dénivelés affichés.
- Analyse de récupération déterministe comparant les 7 derniers jours aux 28 jours personnels précédents, avec indicateurs, observations, écarts normalisés et niveau de confiance.
- Analyse du sommeil fondée sur les nuits disponibles : moyennes sur 7 et 30 nuits, écarts atypiques à la variabilité personnelle et recommandations descriptives.
- Contexte d’entraînement (séances et durée récente comparées à la moyenne hebdomadaire précédente), séparé du score de récupération.
- Route locale protégée par la session jumelée pour lire l’analyse; champs d’effet d’entraînement exposés lorsqu’ils sont présents.

### Limites connues

- Le score de récupération et les anomalies de sommeil sont descriptifs, sans valeur médicale ni validation clinique.
- L’API importée ne fournit pas de charge d’entraînement normalisée; aucune charge n’est calculée dans cette tranche.
- Les corrélations et le coach IA restent prévus pour v0.4; les rapports, objectifs persistants, calendrier et prédictions de course restent prévus pour v0.5.

## [0.2.0] — 2026-12-10

### Ajouté

- Première tranche d’intégration de la Personal API Garmin : test d’authentification local et stockage de la clé dans le coffre-fort du système.
- Synchronisation locale des activités, résumés journaliers, sommeil et VFC, avec normalisation, déduplication et historique.
- Synchronisation au démarrage si les données réussies ont plus de 24 h, puis vérification horaire pendant que le backend tourne.
- Déclenchement manuel et état de synchronisation dans les réglages locaux.
- Migration SQLite `0002_garmin_sync` et routes locales de lecture des données synchronisées.
- Fenêtrage du sommeil sur 31 jours maximum, sans lacune ni chevauchement, après observation d’un HTTP 400 Garmin sur les plages plus longues.
- Validation locale en direct : import réussi, puis répétition de la même période sans ajout de doublons.

### Limites connues

- Affichage analytique des données Garmin dans les vues principales (v0.3).
- La disponibilité de chaque indicateur dépend des droits Garmin et des appareils du compte; une mesure absente reste indisponible.

## [0.1.0] — 2026-12-10

### Ajouté

- Socle FastAPI local, SQLite et migration Alembic initiale.
- Code de jumelage à usage unique, session HTTP-only et protection CSRF/origine.
- Données de démonstration synthétiques servies séparément de la base personnelle.
- Assistant de premier lancement, préférences locales et interface de démonstration responsive.

### Suite de la feuille de route

- Connexion et synchronisation Garmin (v0.2), analyses personnalisées (v0.3), fournisseur IA (v0.4), rapports et objectifs (v0.5).
