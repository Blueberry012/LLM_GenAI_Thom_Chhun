# Compte rendu — bcbs239_1

> Document produit en local par l'assistant. Les citations « … » viennent de la transcription automatique (ce qui a été dit, avec l'heure dans l'enregistrement). Le résumé, les reformulations et les définitions sont **générés** : ils doivent être relus.

## Résumé (généré)

- Contrôler l'intégrité des données : assurer qu'elles ne sont pas modifiées de manière non autorisée et que leur fiabilité est préservée (00:01–00:12)
- Définir des indicateurs de qualité (Data Quality KPIs) : taux de complétude des chances obligatoires, nombre de données, identifiant en doublant, pourcentage d'enregistrements rejetés, nombre d'anomalies non résolues (00:12–00:31)
- Associés à des seuils d'alerte et règles d'escalade : notification aux responsables concernés lorsqu'un seuil est dépassé pour analyse de cause (00:31–00:44)
- Plan de remédiation : définir un plan de remédiation, identifier un responsable et suivre la résolution jusqu'à la clôture (00:49–01:01)
- Architecture des données : répartition entre applications historiques, bases relationnelles, entrepôts de données ou plateformes plus récentes (01:02–01:18)
- Problème de vue consolidée des risques : l'architecture peut rendre difficile l'obtention d'une vue consolidée des risques (01:20–01:25)
- Cartographier les flux de données (01:26–01:29)

## Décisions (validées)

- (aucune)

## Actions (validées)

- (aucune)

## Questions ouvertes (validées)

- (aucune)

## À valider (proposé par l'assistant, pas encore relu)

- **A1** Définir des indicateurs de qualité ou Data Quality KPIs — responsable : non précisé — échéance : non précisée
  - dit à 00:12–00:19 : « Pour suivre ces dimensions, nous pouvons définir des indicateurs de qualité ou Data Quality KPIs »
- **A2** Associer les indicateurs à des seuils d'alerte et des règles d'escalade — responsable : non précisé — échéance : non précisée
  - dit à 00:31–00:38 : « Ces indicateurs doivent être associés à des seuils d'alerte et à des règles d'escalade. »
- **A3** Envoyer une notification aux responsables concernés lorsqu'un seuil est dépassé — responsable : non précisé — échéance : non précisée
  - dit à 00:38–00:44 : « Lorsqu'un seuil est dépassé, une notification doit être adressée aux responsables concernés »
- **A4** Realiser une analyse de cause après notification — responsable : non précisé — échéance : non précisée
  - dit à 00:44–00:48 : « afin qu'une analyse de cause soit réalisée. »
- **A5** Définir un plan de remédiation, identifier un responsable et suivre la résolution jusqu'à la clôture — responsable : non précisé — échéance : non précisée
  - dit à 00:49–01:01 : « L'objectif n'est pas simplement de mesurer les anomalies, il faut aussi définir un plan de remédiation et identifier un responsable et suivre la résolution jusqu'à la clôture. »
- **A6** Cartographier les flux de données — responsable : non précisé — échéance : non précisée
  - dit à 01:26–01:29 : « Donc, nous devons cartographier les flux de données »
- **A7** Documenter les systèmes sources et identifier les transformations appliquées à chaque étape — responsable : non précisé — échéance : non précisée
  - dit à 01:30–01:35 : « [S014 01:30] documenter les systèmes sources et identifier les transformations appliquées à chaque étape. »
- **A8** Documenter les rejets et investiguer les écarts significatifs — responsable : non précisé — échéance : non précisée
  - dit à 02:14–02:20 : « [S024 02:14] Les rejets ensuite doivent être documentés et les écarts significatifs doivent faire l'objet d'une investigation. »
- **D1** Les traitements manuels critiques doivent être documentés, contrôlés et réduits
  - dit à 02:55–03:02 : « En revanche, les traitements manuels critiques doivent être documentés, contrôlés et réduits lorsque cela est possible. »
- **A9** L'architecture doit être suffisamment adaptable pour répondre à une demande d'urgence de la direction ou du superviseur — responsable : non précisé — échéance : non précisée
  - dit à 03:03–03:13 : « L'architecture doit être aussi suffisamment adaptable pour répondre à une demande d'urgence de la direction ou du superviseur, y compris »
- **Q1** Comment l'architecture doit-elle être suffisamment adaptable pour répondre à une demande d'urgence de la direction ou du superviseur, y compris en période de crise ?
  - dit à 03:03–03:14 : « L'architecture doit être aussi suffisamment adaptable pour répondre à une demande d'urgence de la direction ou du superviseur, y compris
[S037 03:14] en période de crise. »

## Termes métier (définitions du glossaire, pas dites pendant l'échange)

- **Architecture des données** (01:02–01:13) : Organisation des systèmes, plateformes, flux et composants qui stockent et transforment les données.
- **Data Quality KPI** (00:12–00:19) : Indicateur clé servant à mesurer une dimension de la qualité des données.
- **Entrepôt de données** (01:13–01:18) : Plateforme centralisant des données structurées pour l’analyse et le reporting.
- **Flux de données** (01:26–01:29) : Circulation des données entre systèmes ou étapes de traitement.
- **Intégrité des données** (00:01–00:08) : Préservation de l’exactitude et de la cohérence des données, notamment contre les modifications non autorisées.
- **Plateforme de données** (01:44–01:47) : Environnement technologique permettant de collecter, stocker, transformer et exploiter des données.
- **Fichier Excel** (02:37–02:40) : Fichier de tableur pouvant être utilisé pour des analyses ou manipulations manuelles de données.
- **Système source** (01:30–01:35) : Système dans lequel une donnée est initialement produite ou enregistrée.
- **Automatisation** (02:34–02:37) : Exécution d’un traitement par un système avec une intervention manuelle réduite.
- **Exposition** (01:51–01:57) : Montant ou position financière à risque vis-à-vis d’un client, d’une contrepartie ou d’un ensemble d’activités.
- **Période de crise** (03:14–03:14) : Période durant laquelle les conditions de marché ou de fonctionnement se dégradent et exigent une information rapide.
- **Reporting des risques** (03:14–03:17) : Production et présentation d’informations permettant de suivre et de piloter les risques.
- **Superviseur** (03:03–03:13) : Autorité ou instance chargée de surveiller le respect des exigences applicables à un établissement.
