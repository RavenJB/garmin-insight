# Revue de sécurité ciblée — v0.7

Date : 11 décembre 2026  
Périmètre : dépôt Garmin Insight, frontière HTTP locale, secrets, fournisseur IA, export et démarrage.

## Résumé

La revue ciblée n’a pas identifié de vulnérabilité exploitable dans les parcours examinés. La v0.7 ajoute des tests de régression autour de contrôles existants et refuse désormais toute origine de développement qui n’est pas une URL HTTP explicite de boucle locale. Cette conclusion ne vaut pas audit indépendant ni garantie d’absence de vulnérabilité.

## Parcours examinés

- FastAPI : contrôle Host, Origin, CORS, cookies de session, expiration du jumelage, CSRF sur les mutations et authentification des routes personnelles.
- Secrets : coffre système pour les clés Garmin/OpenAI, absence de renvoi en API, erreurs de validation sans valeur saisie.
- Sorties réseau : client Garmin vers le service officiel, OpenAI vers son URL fixe, Ollama limité à localhost; consentement explicite par analyse externe.
- Données et sorties : accès SQLite via SQLAlchemy, suppression locale et neutralisation des formules CSV.
- Frontend public : démonstration synthétique sur GitHub Pages et absence de mécanisme de contournement PNA vers localhost.
- Automatisation : installation temporaire SQLite, démarrage du vrai backend et de Vite, sans compte utilisateur.

## Contrôles exercés

- Jumelage à usage unique et expiration après cinq minutes; expiration/révocation de session.
- Origine Vite n’acceptant que `localhost`, une adresse IPv4 de boucle locale ou `::1`, sans chemin, identifiant, requête ni fragment.
- Rejet d’un Origin distant et d’un Host inattendu; prévol PNA refusé (HTTP 400 par le middleware CORS), sans en-tête `Access-Control-Allow-Private-Network`. L’en-tête `Access-Control-Allow-Origin` peut être présent pour l’origine autorisée, mais le refus PNA reste effectif.
- Smoke test de démarrage avec migrations réelles sur un répertoire temporaire, routes de santé et démo, refus de routes privées sans session et interface Vite.
- Le script Windows lance désormais Vite directement par Node, avec un port strict; le nettoyage frontend reste dans le bloc `finally` du script.
- Audit npm de production et `pip-audit` dans GitHub Actions à chaque push/PR et chaque semaine.

## Limites

- Il s’agit d’une revue du code et de tests ciblés, pas d’un pentest, d’une modélisation exhaustive ou d’une certification.
- Les tests automatiques ne contactent ni Garmin ni OpenAI et n’utilisent aucune donnée réelle. Le coffre système est remplacé par un faux en mémoire dans les tests de routes.
- Le smoke test vérifie les contrats HTTP côté serveur. Il ne reproduit pas toutes les versions de navigateurs ni les décisions PNA, contexte sécurisé ou permissions du système.
- La sécurité du poste, des dépendances système, du navigateur, du trousseau, d’Ollama et du compte Garmin demeure hors périmètre.
- Les audits de dépendances peuvent révéler de nouvelles vulnérabilités ultérieurement; leurs résultats CI sont l’état vérifié au moment de l’exécution.

## Résultats des commandes locales

- Backend : `pytest` — 73 tests réussis.
- Frontend : Vitest — 12 tests réussis; build TypeScript/Vite réussi (avertissement actuel sur le chunk JavaScript principal supérieur à 500 kB).
- Ruff : vérification réussie.
- Smoke test réel FastAPI + Vite — réussi sur Windows, avec migration SQLite temporaire et arrêt propre.
- `npm audit --omit=dev --audit-level=high` — aucune vulnérabilité trouvée.
- `pip-audit` est configuré en CI, mais n’a pas été exécuté dans cet environnement local; les statuts GitHub Actions après push devront être consultés séparément.
