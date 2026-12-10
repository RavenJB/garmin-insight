---
name: Garmin Insight
description: Votre laboratoire personnel de performance.
colors:
  primary: "#c6f15a"
  canvas: "#101310"
  sidebar: "#111411"
  surface: "#151915"
  surface-raised: "#191e19"
  line: "#2a3029"
  text: "#edf0e9"
  muted: "#9da69a"
  faint: "#687165"
  danger: "#f0a08e"
typography:
  display:
    fontFamily: "IBM Plex Sans, sans-serif"
    fontSize: "clamp(24px, 2.2vw, 31px)"
    fontWeight: 500
    lineHeight: 1.15
    letterSpacing: "-0.04em"
  headline:
    fontFamily: "IBM Plex Sans, sans-serif"
    fontSize: "20px"
    fontWeight: 500
    lineHeight: 1.3
  body:
    fontFamily: "IBM Plex Sans, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "IBM Plex Sans, sans-serif"
    fontSize: "10px"
    fontWeight: 500
    letterSpacing: "0.08em"
  numeric:
    fontFamily: "IBM Plex Mono, monospace"
    fontSize: "inherit"
    fontWeight: 400
rounded:
  sm: "6px"
  md: "8px"
  lg: "12px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  2xl: "32px"
components:
  button-primary:
    backgroundColor: "#c6f15a"
    textColor: "#17200e"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  surface:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.lg}"
    padding: "16px 19px"
  demo-chip:
    backgroundColor: "#171d14"
    textColor: "#d4ef9a"
    rounded: "{rounded.md}"
    padding: "5px 8px"
---

# Design System: Garmin Insight

## Overview

**Le Registre d’Exposition.** Le tableau présente la journée et la semaine comme un carnet d’observation : des valeurs lisibles, des comparaisons calmes et une charge figurée par des bandes finement hachurées. Les hachures identifient la charge visuellement et restent compréhensibles sans dépendre uniquement de la couleur.

Le registre privilégie la lecture rapide sur un fond sombre, avec des surfaces plates, des traits fins et un accent citron réservé aux états utiles. Les informations de démonstration restent explicitement identifiées comme synthétiques.

## Colors

**La Règle du Signal.** Le vert citron marque l’action, l’état sélectionné et les données de charge mises en évidence. Le fond presque noir et les surfaces charbon construisent la hiérarchie; les gris doux portent les libellés secondaires. Les états d’erreur utilisent la couleur danger avec un libellé textuel.

## Typography

IBM Plex Sans forme la voix principale, avec une hiérarchie compacte : titres de page entre 24 et 31 px, sous-titres autour de 20 px, texte courant de 13 px et annotations autour de 10 px. IBM Plex Mono réserve les chiffres tabulaires aux mesures et aux dates comparées.

**La Règle des Mesures.** Garder les chiffres alignés et les unités distinctes; une mesure doit rester facile à comparer d’une carte à l’autre.

## Layout

Sur grand écran, la navigation latérale fixe accompagne une zone de contenu centrée et large. Le tableau d’ensemble met l’état de récupération avant les quatre indicateurs, puis aligne le graphique sommeil/VFC et le registre de charge hebdomadaire. Sous 780 px, la navigation passe en barre fixe basse et les panneaux de comparaison s’empilent. Le contenu ne dépasse pas une largeur mobile de 320 px.

## Elevation & Depth

La profondeur vient des écarts de ton et de bordures fines, pas d’ombres portées sur les surfaces. Un flou discret est réservé à la barre supérieure collante; l’ombre douce du tooltip sert uniquement à le détacher du graphique.

## Shapes

Les contrôles ont des angles discrets de 6 à 8 px. Les panneaux utilisent environ 11 à 12 px et une bordure gris charbon. Les champs gardent une hauteur tactile proche de 39 px et un contour de focus citron clairement visible.

## Components

**La Règle du Registre.** Les panneaux de mesure gardent les mêmes en-têtes, unités et notes de source. Les graphiques exposent leurs séries en texte accessible et décrivent les données manquantes au lieu de les inventer.

- **Bouton primaire :** fond citron, texte charbon, hauteur minimale de 40 px; hover éclairci et focus visible.
- **Surface :** fond charbon surélevé d’un ton, bordure fine, rayon doux; le contenu garde ses marges selon la densité de la page.
- **Pastille de démonstration :** petit repère teinté citron avec le libellé « Mode démo »; ne pas retirer le libellé au profit d’un simple point coloré.
- **Registre de charge :** barres verticales hachurées, étiquetées par jour et unité, avec la charge exacte disponible au survol et dans le texte accessible.

## Do's and Don'ts

- **Faire :** distinguer mesure Garmin, indicateur calculé et exemple synthétique par un libellé proche de la valeur.
- **Faire :** employer les hachures pour coder une intensité de charge et garder le contraste des libellés.
- **Faire :** réduire les graphiques à une question claire et nommer leurs unités et périodes.
- **Éviter :** une lueur citron étendue, les dégradés décoratifs ou les panneaux empilés sans ordre de lecture.
- **Éviter :** afficher une valeur de démonstration comme une mesure personnelle.
- **Éviter :** utiliser uniquement la couleur pour communiquer un état.

La légende décorative en capitales « PREMIER LANCEMENT » reste une exception de l’écran d’accueil; elle n’est pas une règle typographique à répliquer.
