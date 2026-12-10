# Sécurité

Merci de signaler une vulnérabilité sans publier de données personnelles ni de secrets. Les signalements non urgents peuvent être ouverts dans une issue privée au dépôt une fois celui-ci créé; pour un problème sensible, contactez d’abord les mainteneurs par un canal privé.

## Périmètre v0.1

Garmin Insight v0.1 est une application mono-utilisateur locale. Le backend se lie à `127.0.0.1` par défaut, valide `Host` et `Origin`, restreint CORS aux origines locales configurées, utilise un code de jumelage à usage unique, et exige un jeton CSRF pour les mutations. Les secrets Garmin et IA ne sont pas encore pris en charge.

Ne liez pas le backend à une interface réseau publique. Ne placez aucune vraie donnée dans le dépôt ou les rapports de bug. Signalez les problèmes qui permettent à un site externe d’atteindre des routes locales, de lire les données du navigateur, de contourner le jumelage ou de provoquer une exposition de secrets.
