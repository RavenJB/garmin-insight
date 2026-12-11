# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Décidé par l’utilisateur : React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Recharts, Lucide, React Router et TanStack Query; backend Python 3.12+, FastAPI, Pydantic, SQLAlchemy, SQLite, Alembic et Pytest. Le produit local est servi par FastAPI; GitHub Pages accueille la présentation, la documentation et la démo.

## Users

Des personnes qui souhaitent comprendre leur progression à partir de leurs propres données Garmin. Le produit doit mettre en avant le sport principal choisi par l’utilisateur; pour ce dépôt, l’usage prioritaire est la musculation et le powerlifting, avec le vélo en complément et la course facultative. Chaque utilisateur exécute l’application sur son ordinateur et configure son propre compte.

## Product Purpose

Garmin Insight transforme des données sportives et de bien-être en tendances, explications et conseils compréhensibles. La réussite signifie que l’utilisateur peut relier ses mesures à son entraînement et prendre des décisions plus éclairées, sans dépendre d’un service centralisé.

## Positioning

Un laboratoire de performance personnel, installé localement, qui analyse la chronologie Garmin de l’utilisateur avec des règles transparentes et peut ajouter un fournisseur d’IA choisi par celui-ci. Le projet utilise la Personal API officielle et n’automatise pas la connexion au site Garmin.

## Operating Context

L’application tourne sur la machine de l’utilisateur avec une base SQLite locale. Les données de démonstration sont synthétiques et séparées des enregistrements personnels. Le site GitHub Pages documente le produit et montre la démo; l’interface locale servie par FastAPI est le parcours principal pour les données personnelles.

## Capabilities and Constraints

- Développement par versions progressives, de v0.1 à v1.0; chaque interface doit nommer les capacités réellement disponibles dans la version livrée.
- v0.1 fournit la configuration locale, les préférences et la démo synthétique. La connexion et la synchronisation Garmin sont prévues pour v0.2.
- Le compte Garmin et la clé Personal API appartiennent à chaque utilisateur. La clé n’est montrée qu’une fois et ne doit pas parvenir au frontend.
- Les métriques manquantes ne doivent pas être inventées. Les analyses de récupération ne sont pas des diagnostics médicaux; les corrélations n’établissent pas de causalité.
- Aucun transfert externe de données sans consentement explicite. L’IA générative reste facultative.
- Licence MIT. Le dépôt ne contient pas de données réelles, de témoignages ni de résultats médicaux.

## Brand Commitments

Le nom est Garmin Insight et le slogan est « Your personal performance lab. » La documentation et l’expérience principale sont en français. L’interface vise un fond sombre, des surfaces noires, des bordures discrètes et un accent vert citron; elle doit rester sobre, lisible et adaptée au mobile. Le nom Garmin désigne la source de données et n’implique aucune affiliation ou approbation par Garmin.

## Evidence on Hand

Le brief du produit constitue le cahier des charges. Aucune donnée réelle ni capture de référence n’est fournie. Tout exemple préchargé doit être inventé, cohérent et identifié explicitement comme synthétique.

## Product Principles

1. Garder les données et les secrets sur la machine de la personne.
2. Distinguer une mesure Garmin d’un indicateur calculé par l’application.
3. Rendre les analyses vérifiables et proportionnées à la qualité des données.
4. Afficher l’absence de données plutôt que de combler les trous.
5. Livrer progressivement sans présenter une fonctionnalité future comme acquise.
