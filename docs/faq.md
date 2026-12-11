# FAQ et dépannage

## Données Garmin

### Où obtenir ma clé Garmin ?

Garmin Insight utilise la Personal API officielle pour votre propre compte. Suivez le parcours décrit dans la [FAQ Garmin Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-faq). Lors de la connexion, Garmin reçoit la clé pour la vérifier; après accord explicite, l’application la stocke dans le coffre-fort du système. La clé n’est pas renvoyée à l’interface.

### Pourquoi le code de jumelage est-il refusé ?

Le code affiché dans le terminal est à usage unique et expire après cinq minutes. Saisissez-le dans l’interface locale (`127.0.0.1` ou `localhost`) sans relancer le backend. Après expiration ou redémarrage, utilisez le nouveau code affiché au terminal.

### Comment importer mes activités ?

Après la configuration, lancez **Synchroniser maintenant** dans Réglages ou sur le tableau de bord. Le backend doit rester actif pendant l’import. La vérification automatique se fait seulement pendant que l’application tourne; elle ne continue pas quand l’ordinateur est éteint. La première synchronisation tente d’importer les 90 derniers jours. Les données disponibles dépendent des réponses accordées à votre compte Garmin.

### Pourquoi mes séances de musculation ne montrent-elles pas les charges, séries ou répétitions ?

L’application affiche seulement les champs réellement renvoyés par Garmin. Si les détails d’exercice ne sont pas présents, Garmin Insight n’invente ni charge, ni répétitions, ni groupes musculaires. Le volume de renforcement est alors décrit avec les séances et durées disponibles.

### Une erreur 403 apparaît pendant l’import ou la connexion

Vérifiez que la clé a été créée pour la Personal API, qu’elle est encore valide et que le test se fait depuis votre instance locale. En cas de doute, déconnectez Garmin dans Réglages puis reconnectez la clé en cochant le consentement au test. Une réponse de Garmin peut aussi signaler une restriction de compte ou une indisponibilité externe; l’application ne peut pas modifier les autorisations du compte.

## Jumelage et sécurité

### Pourquoi l’application redemande-t-elle un jumelage après un redémarrage ?

Les sessions sont conservées en mémoire et expirent après douze heures. Un redémarrage du backend invalide la session; relancez l’assistant et utilisez le nouveau code du terminal. Les données SQLite et les clés du coffre-fort restent locales.

### GitHub Pages peut-il lire mes données locales ?

Non. GitHub Pages présente seulement une démo synthétique. Les navigateurs peuvent bloquer les requêtes d’un site public vers `localhost`; Garmin Insight ne contourne pas cette protection. Utilisez l’interface servie par votre instance locale pour accéder aux données personnelles.

### Comment supprimer mes données et mes clés ?

Dans Réglages, choisissez **Supprimer les données locales** puis confirmez. Cela efface les enregistrements applicatifs et les clés stockées par Garmin Insight dans le coffre-fort système. Cette suppression n’efface pas vos données Garmin Connect et ne constitue pas un export de sauvegarde.

## Intelligence artificielle

### Ollama n’est pas reconnu dans PowerShell

La clé/API Ollama Cloud du site ne remplace pas l’application locale Ollama utilisée par ce projet. Installez [Ollama pour votre système](https://ollama.com/download), puis ouvrez un nouveau terminal et vérifiez `ollama --version` et `ollama list`. Téléchargez un modèle local avec `ollama pull <nom-du-modèle>`, puis sélectionnez-le dans Réglages. L’adresse Ollama distante et les modèles Ollama Cloud sont refusés afin de garder le traitement local.

### Pourquoi un fournisseur IA est-il indisponible ?

Vérifiez que le modèle sélectionné est installé et qu’Ollama répond sur `http://127.0.0.1:11434`, ou que la clé OpenAI est configurée dans Réglages. La clé OpenAI reste dans le coffre-fort système. Chaque analyse OpenAI demande un consentement distinct; seuls les indicateurs résumés nécessaires sont transmis. Sans fournisseur IA, l’analyse déterministe locale continue de fonctionner.

### Une réponse du modèle ne respecte pas le format attendu

Le backend valide chaque réponse structurée. Réessayez une fois; si le fournisseur renvoie encore un résultat invalide ou indisponible, utilisez le coach déterministe local. Les mesures chiffrées et recommandations d’entraînement affichées proviennent des règles locales, pas du texte génératif.

## Installation locale

### Un port 8000 ou 5173 est déjà utilisé

Fermez l’instance Garmin Insight qui l’utilise, puis relancez `scripts/dev.ps1` (Windows) ou `bash scripts/dev.sh` (macOS/Linux). Le script vérifie les ports pour éviter de remplacer un service existant.

### L’installation Windows indique que Python, Node.js ou npm est trop ancien

Installez Python 3.12+, Node.js 20.19+ ou 22.12+, et npm 10+, ouvrez un nouveau terminal et relancez `./scripts/install.ps1`. Le script n’efface pas automatiquement votre environnement virtuel existant.

### Où se trouve la base locale ?

Sous Windows : `%LOCALAPPDATA%\GarminInsight\garmin-insight.sqlite3`. Sous macOS/Linux : `$XDG_DATA_HOME/garmin-insight/`, ou `~/.local/share/garmin-insight/` si `XDG_DATA_HOME` n’est pas défini. Ne partagez pas cette base : elle peut contenir des données de santé.
