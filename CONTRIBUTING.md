# Contribuer

Les contributions sont bienvenues. Le projet avance par versions : consultez `CHANGELOG.md` et gardez les fonctionnalités non livrées clairement étiquetées.

## Principes

- Ne commitez ni clé, ni jeton, ni base personnelle, ni données d’entraînement réelles.
- Gardez la démo synthétique et indépendante des tables de données réelles.
- Toute mesure ou recommandation doit nommer sa source, son unité et ses limites.
- Avant d’ajouter une donnée Garmin, vérifiez l’endpoint dans la documentation Personal API officielle et notez les champs manquants.
- Les tests utilisent des doubles HTTP et des données fabriquées; aucun compte Garmin n’est nécessaire.

## Vérifications locales

```powershell
python -m pytest
ruff check .
cd frontend
npm ci
npm run test
npm run build
```

Proposez des changements limités, documentez les limites restantes et ne publiez pas de données personnelles dans une issue ou capture d’écran.
