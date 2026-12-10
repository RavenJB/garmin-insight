# Journal des modifications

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
