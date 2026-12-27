# Compte rendu — lcbft_1

> Document produit en local par l'assistant. Les citations « … » viennent de la transcription automatique (ce qui a été dit, avec l'heure dans l'enregistrement). Le résumé, les reformulations et les définitions sont **générés** : ils doivent être relus.

## Résumé (généré)

- Il peut refléter un grand nombre de faux positifs. (01:31–01:33)
- mais aussi des différences dans les règles de qualification ou dans la complexité des dossiers. (01:34–01:39)
- Il faut donc analyser les résultats selon plusieurs dimensions, le type de client, le scénario de détection, le produit bancaire, la zone géographique et le niveau de risque. (01:40–01:50)
- L'objectif est d'identifier les règles peu pertinentes, de réduire les alertes, inutiles sans dégrader la détection et améliorer l'allocation des ressources aux dossiers les plus importants. (01:51–02:04)
- L'utilisation de modèles de machine learning nécessite une gouvernance spécifique. Les données d'entraînement doivent être contrôlées, les performances évaluées et les limites du modèle documenté aussi. (02:04–02:18)
- Il faut noter aussi qu'il faut examiner l'explicabilité, les biais éventuels et les risques liés au changement de comportement. (02:21–02:32)
- Un modèle qui produit par exemple un score élevé doit pouvoir fournir des éléments compréhensibles permettant à l'analyste de poursuivre son investigation. (02:33–02:41)
- La décision finale doit rester inscrite dans un processus de contrôle adapté et ne pas être assimilée mécaniquement au résultat d'un algorithme. (02:41–02:51)

## Décisions (validées)

- (aucune)

## Actions (validées)

- (aucune)

## Questions ouvertes (validées)

- (aucune)

## À valider (proposé par l'assistant, pas encore relu)

- **D1** L'objectif est d'identifier les règles peu pertinentes, de réduire les alertes inutiles sans dégrader la détection et améliorer l'allocation des ressources aux dossiers les plus importants
  - dit à 01:51–02:04 : « L'objectif est d'identifier les règles peu pertinentes, de réduire les alertes, inutiles sans dégrader la détection et améliorer l'allocation des ressources aux dossiers les plus importants. »
- **D2** L'utilisation de modèles de machine learning nécessite une gouvernance spécifique
  - dit à 02:04–02:12 : « L'utilisation de modèles de machine learning nécessite une gouvernance spécifique. »
- **D3** Les données d'entraînement doivent être contrôlées, les performances évaluées et les limites du modèle documentées
  - dit à 02:12–02:19 : « Les données d'entraînement doivent être contrôlées, les performances évaluées et les limites du modèle documenté aussi. »
- **D4** Il faut examiner l'explicabilité, les biais éventuels et les risques liés au changement de comportement
  - dit à 02:21–02:32 : « Il faut examiner l'explicabilité, les biais éventuels et les risques liés au changement de comportement. »
- **D5** Un modèle qui produit un score élevé doit pouvoir fournir des éléments compréhensibles permettant à l'analyste de poursuivre son investigation
  - dit à 02:33–02:41 : « Un modèle qui produit par exemple un score élevé doit pouvoir fournir des éléments compréhensibles permettant à l'analyste de poursuivre son investigation. »
- **D6** La décision finale doit rester inscrite dans un processus de contrôle adapté et ne pas être assimilée mécaniquement au résultat d'un algorithme
  - dit à 02:41–02:51 : « La décision finale doit rester inscrite dans un processus de contrôle adapté et ne pas être assimilée mécaniquement au résultat d'un algorithme. »
- **D7** Retenir que la SCBFT repose sur plusieurs composantes complémentaires
  - dit à 02:57–03:03 : « retenons que la SCB:FT repose sur plusieurs composantes complémentaires. »
- **A1** Identifier le bénéficiaire effectif — responsable : non précisé — échéance : non précisée
  - dit à 03:09–03:15 : « l'identification du bénéficiaire effectif et l'évaluation du risque associé à la relation d'affaires. »

## Termes métier (définitions du glossaire, pas dites pendant l'échange)

- **KPI** (00:48–00:53) : Key Performance Indicator : indicateur clé de performance.
- **Score de risque / risk score** (00:37–00:47) : Valeur calculée pour estimer ou classer un niveau de risque.
- **Faux positif / false positive** (01:10–01:20) : Alerte qui, après vérification, ne correspond pas au risque recherché.
- **Data Lineage** (00:25–00:36) : Traçabilité du parcours d’une donnée entre sa source et ses différentes utilisations.
- **Alerte** (00:54–01:29) : Signal généré par un contrôle ou un système de surveillance et nécessitant une évaluation.
- **Scénario de détection** (01:43–01:50) : Ensemble de règles ou de critères conçu pour identifier un type de comportement à risque.
- **Données d’entraînement** (02:12–02:18) : Données utilisées pour entraîner un modèle de Machine Learning.
- **Machine Learning** (02:04–02:12) : Techniques permettant à un système d’apprendre des régularités à partir de données.
- **Explicabilité** (02:21–02:32) : Capacité à comprendre et à justifier les résultats d’un modèle.
- **Investigation** (02:33–02:41) : Analyse approfondie des éléments disponibles pour comprendre une alerte.
- **Bénéficiaire effectif** (03:09–03:15) : Personne physique qui possède ou contrôle effectivement une entité, selon les critères légaux applicables.
- **Relation d’affaires** (03:09–03:15) : Relation professionnelle entre un client et un établissement assujetti, dans le cadre de ses activités.
