# Sécurité et données locales

## Frontière navigateur–backend

- Le serveur écoute sur `127.0.0.1` par défaut et n’active pas de wildcard CORS.
- `Host` doit être exactement une adresse locale autorisée; les en-têtes `Origin` sont vérifiés sur toutes les requêtes. Les requêtes d’écriture sans `Origin` sont refusées.
- Les mutations requièrent un cookie de session `HttpOnly`, `SameSite=Strict` et un en-tête `X-GI-CSRF` imprévisible associé à cette session.
- Le jumelage utilise un code à usage unique affiché dans le terminal, valable cinq minutes. Il n’est pas envoyé par le serveur à une page arbitraire.
- CORS n’est qu’une couche. La validation d’hôte, d’origine, le code de jumelage, les sessions et le jeton CSRF sont appliqués séparément.
- Aucune réponse API ne contient de clé Garmin, de clé IA ou de jeton fournisseur.
- Les mutations de configuration et d’analyse IA exigent la session locale et le jeton CSRF. Les clés sont envoyées uniquement au backend local pendant leur enregistrement, puis stockées dans le coffre-fort système; l’API ne les renvoie jamais.
- OpenAI ne reçoit des indicateurs que lors d’une demande de synthèse accompagnée d’une confirmation explicite. La charge ne contient que les résumés de la période choisie, pas l’historique brut ni les identifiants d’activité. La confirmation est redemandée à chaque requête.
- L’URL Ollama est limitée à localhost et les redirections sont désactivées afin d’éviter qu’une adresse configurée n’envoie les données à un hôte externe.

## GitHub Pages, PNA/LNA et contexte sécurisé

Une page hébergée sur GitHub Pages est une origine publique qui essaie de joindre une origine locale. Les navigateurs peuvent interposer les contrôles d’accès réseau privé/local et demander une permission spécifique ou bloquer la requête. PNA, CORS et le contexte sécurisé ne garantissent pas à eux seuls une intégration stable. Garmin Insight ne demande pas à l’utilisateur de désactiver les règles du navigateur, ne renvoie pas `Access-Control-Allow-Private-Network`, et ne permet pas à Pages d’appeler le backend. Pour les données personnelles, ouvrez le frontend servi par l’instance FastAPI locale; le site Pages reste une démo statique.

Référence : [contrôles d’accès au réseau local dans Chrome](https://developer.chrome.com/docs/modern-web-guidance/guides/security/local-network-access) et [guide MDN sur l’accès réseau local](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Local_network_access).

## Stockage

Les préférences et la configuration du fournisseur sont dans un répertoire de données utilisateur hors dépôt. Les bases SQLite et fichiers `.env` sont ignorés par Git. Les clés Garmin et OpenAI sont stockées dans le coffre-fort du système; la suppression de toutes les données locales supprime aussi ces clés.
