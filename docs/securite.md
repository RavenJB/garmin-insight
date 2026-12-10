# Sécurité et données locales

## Frontière navigateur–backend

- Le serveur écoute sur `127.0.0.1` par défaut et n’active pas de wildcard CORS.
- `Host` doit être exactement une adresse locale autorisée; les en-têtes `Origin` sont vérifiés sur toutes les requêtes. Les requêtes d’écriture sans `Origin` sont refusées.
- Les mutations requièrent un cookie de session `HttpOnly`, `SameSite=Strict` et un en-tête `X-GI-CSRF` imprévisible associé à cette session.
- Le jumelage utilise un code à usage unique affiché dans le terminal, valable cinq minutes. Il n’est pas envoyé par le serveur à une page arbitraire.
- CORS n’est qu’une couche. La validation d’hôte, d’origine, le code de jumelage, les sessions et le jeton CSRF sont appliqués séparément.
- Aucune réponse API ne contient de clé Garmin, de clé IA ou de jeton fournisseur en v0.1.

## GitHub Pages, PNA/LNA et contexte sécurisé

Une page hébergée sur GitHub Pages est une origine publique qui essaie de joindre une origine locale. Les navigateurs peuvent interposer les contrôles d’accès réseau privé/local et demander une permission spécifique ou bloquer la requête. PNA, CORS et le contexte sécurisé ne garantissent pas à eux seuls une intégration stable. Garmin Insight ne demande pas à l’utilisateur de désactiver les règles du navigateur, ne renvoie pas `Access-Control-Allow-Private-Network`, et ne permet pas à Pages d’appeler le backend. Pour les données personnelles, ouvrez le frontend servi par l’instance FastAPI locale; le site Pages reste une démo statique.

Référence : [contrôles d’accès au réseau local dans Chrome](https://developer.chrome.com/docs/modern-web-guidance/guides/security/local-network-access) et [guide MDN sur l’accès réseau local](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Local_network_access).

## Stockage

Les préférences v0.1 sont dans un répertoire de données utilisateur hors dépôt. Les bases SQLite et fichiers `.env` sont ignorés par Git. Une prochaine étape doit stocker les clés dans un magasin de secrets du système d’exploitation, ou avec protection explicite, avant d’ajouter des credentials.
