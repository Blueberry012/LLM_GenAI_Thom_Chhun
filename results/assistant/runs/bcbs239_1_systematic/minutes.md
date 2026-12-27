# Compte rendu — bcbs239_1

> Document produit en local par l'assistant. Les citations « … » viennent de la transcription automatique (ce qui a été dit, avec l'heure dans l'enregistrement). Le résumé, les reformulations et les définitions sont **générés** : ils doivent être relus.

## Résumé (généré)

- Contrôler l'intégrité des données : assurer qu'elles ne sont pas modifiées de manière non autorisée et que leur fiabilité est préservée (00:01–00:12)
- Définir des indicateurs de qualité (Data Quality KPIs) : taux de complétude des chances obligatoires, nombre de données, identifiant en doublant, pourcentage d'enregistrements rejetés, nombre d'anomalies non résolues (00:12–00:31)
- Associer les indicateurs à des seuils d'alerte et règles d'escalade (00:31–00:38)
- Notifier les responsables concernés lorsqu'un seuil est dépassé pour réaliser une analyse de cause (00:38–00:44)
- Définir un plan de remédiation, identifier un responsable et suivre la résolution jusqu'à la clôture (00:49–01:01)
- L'architecture des données peut inclure des applications historiques, bases relationnelles, entrepôts de données ou des plateformes plus récentes (01:02–01:18)
- Cette architecture rend difficile l'obtention d'une vue consolidée des risques (01:20–01:25)
- Cartographier les flux de données (01:26–01:29)

## Décisions (validées)

- (aucune)

## Actions (validées)

- (aucune)

## Questions ouvertes (validées)

- (aucune)

## À valider (proposé par l'assistant, pas encore relu)

- **A1** Définir des indicateurs de qualité (Data Quality KPIs) — responsable : non précisé — échéance : non précisée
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
  - dit à 01:30–01:35 : « documenter les systèmes sources et identifier les transformations appliquées à chaque étape. »
- **A8** Effectuer des contrôles à chaque étape — responsable : non précisé — échéance : non précisée
  - dit à 01:58–02:01 : « À chaque étape, des contrôles doivent être réalisés. »
- **A9** Documenter les rejets et investiguer les écarts significatifs — responsable : non précisé — échéance : non précisée
  - dit à 02:14–02:20 : « Les rejets ensuite doivent être documentés et les écarts significatifs doivent faire l'objet d'une investigation. »
- **A10** Automatiser les traitements pour réduire les erreurs et améliorer la traçabilité — responsable : non précisé — échéance : non précisée
  - dit à 02:34–02:37 : « L'automatisation est également un enjeu majeur. »
- **D1** Les traitements manuels critiques doivent être documentés, contrôlés et réduits
  - dit à 02:55–03:02 : « En revanche, les traitements manuels critiques doivent être documentés, contrôlés et réduits lorsque cela est possible. »
- **A11** L'architecture doit être suffisamment adaptable pour répondre à une demande d'urgence de la direction ou du superviseur — responsable : non précisé — échéance : non précisée
  - dit à 03:03–03:13 : « L'architecture doit être aussi suffisamment adaptable pour répondre à une demande d'urgence de la direction ou du superviseur, y compris »

## Termes métier (définitions du glossaire, pas dites pendant l'échange)

- **Application historique** (01:02–01:13) : Application ancienne, souvent appelée système legacy, qui reste utilisée dans l’organisation.
- **Architecture des données** (01:02–01:13) : Organisation des systèmes, plateformes, flux et composants qui stockent et transforment les données.
- **Base relationnelle** (01:02–01:13) : Base de données organisée autour de tables liées entre elles.
- **Complétude** (00:20–00:24) : Degré auquel toutes les données nécessaires sont présentes.
- **Data Quality KPI** (00:12–00:19) : Indicateur clé servant à mesurer une dimension de la qualité des données.
- **Enregistrement rejeté** (00:24–00:31) : Enregistrement refusé lors d’un traitement ou d’un contrôle, généralement en raison d’une anomalie.
- **Entrepôt de données** (01:13–01:18) : Plateforme centralisant des données structurées pour l’analyse et le reporting.
- **Escalade** (00:31–00:38) : Transmission d’une anomalie ou d’un problème à un responsable ou à un niveau de contrôle supérieur.
- **Flux de données** (01:26–01:29) : Circulation des données entre systèmes ou étapes de traitement.
- **Indicateur** (00:12–00:38) : Mesure utilisée pour suivre une situation, une performance ou un niveau de risque.
- **Intégrité des données** (00:01–00:08) : Préservation de l’exactitude et de la cohérence des données, notamment contre les modifications non autorisées.
- **Plan de remédiation** (00:49–01:01) : Plan d’actions destiné à corriger une anomalie et à limiter son risque de réapparition.
- **Seuil d’alerte** (00:31–00:38) : Valeur ou condition à partir de laquelle un contrôle déclenche une alerte.
- **Vue consolidée** (01:20–01:25) : Vue unifiée obtenue en regroupant des informations provenant de plusieurs sources.
- **Automatisation** (02:34–02:37) : Exécution d’un traitement par un système avec une intervention manuelle réduite.
- **Exposition** (01:51–01:57) : Montant ou position financière à risque vis-à-vis d’un client, d’une contrepartie ou d’un ensemble d’activités.
- **Fichier Excel** (02:37–02:40) : Fichier de tableur pouvant être utilisé pour des analyses ou manipulations manuelles de données.
- **Plateforme de données** (01:44–01:47) : Environnement technologique permettant de collecter, stocker, transformer et exploiter des données.
- **Réconciliation** (02:22–02:25) : Comparaison de données ou de résultats pour identifier et expliquer les écarts.
- **Référentiel** (01:48–01:51) : Ensemble structuré de données de référence partagées et maintenues selon des règles définies.
- **Système source** (01:30–01:35) : Système dans lequel une donnée est initialement produite ou enregistrée.
- **Transformation** (01:30–01:35) : Opération appliquée aux données, par exemple un filtrage, un enrichissement, un calcul ou une conversion de format.
- **Traçabilité** (02:45–02:47) : Capacité à retrouver l’origine, les transformations et les actions appliquées à une donnée.
- **Période de crise** (03:14–03:14) : Période durant laquelle les conditions de marché ou de fonctionnement se dégradent et exigent une information rapide.
- **Reporting des risques** (03:14–03:17) : Production et présentation d’informations permettant de suivre et de piloter les risques.
- **Superviseur** (03:03–03:13) : Autorité ou instance chargée de surveiller le respect des exigences applicables à un établissement.
