<!--
RELECTURE — écouter lcbft_1.wav et corriger le texte pour qu'il soit EXACTEMENT ce qui est dit.
- Chaque [[@mm:ss PDF: ... | WHISPER: ...]] est un désaccord : le remplacer par ce qui est réellement dit
 (garder un des deux côtés, ou écrire autre chose). @mm:ss = position dans l'extrait.
- Corriger aussi le reste du texte si besoin. Garder la ponctuation, pas besoin d'être parfait dessus.
- Ne rien noter des hésitations (euh, hum) : on ne les compte pas.
- Quand c'est fini, mettre `statut: relu` ci-dessous et lancer scripts/finalize_excerpts.py
-->
# lcbft_1

statut: relu
audio: lcbft_1.wav
source: Audio 4_LCB_FT/LCB-FT.mp3 [20:46 → 24:01]

`@00:00` La normalisation des données permet de réduire certaines incohérences de format.
`@00:05` La déduplication aide à identifier plusieurs enregistrements correspondant potentiellement à la même personne.
`@00:12` La réconciliation permet de comparer les volumes ou les montants entre les systèmes sources et les plateformes de surveillance.

`@00:21` Nous devons aussi donc... documenter le data lineage, c’est-à-dire le parcours des données entre le système d’origine, les étapes de transformation et les résultats présentés dans l’outil de conformité.

`@00:36` Cette traçabilité permet de comprendre pourquoi une transaction a été analysée, quelles règles lui ont été appliquées et quelles données ont contribué au score de risque.

`@00:47` Pour piloter l’activité, plusieurs KPI peuvent être définis.

`@00:53` La première est le volume d’alertes générées sur une période donnée.
`@00:58` Le deuxième est le délai moyen de traitement d’une alerte.
`@01:01` Le troisième est le nombre de dossiers en attente, parfois appelé backlog.

`@01:07` Nous pouvons également suivre le taux de faux positifs, le taux de conversion des alertes en investigations approfondies et le taux d’alertes dépassant les délais internes de traitement.

`@01:20` Ces indicateurs doivent être interprétés avec prudence.
`@01:24` Un taux élevé de clôture des alertes n’est pas nécessairement synonyme d’efficacité.
`@01:30` Il peut refléter un grand nombre de faux positifs, mais aussi des différences dans les règles de qualification ou dans la complexité des dossiers.

`@01:37` Il faut donc analyser les résultats selon plusieurs dimensions le type de client, le scénario de détection, le produit bancaire, la zone géographique et le niveau de risque.

`@01:50` L’objectif est d’identifier les règles peu pertinentes, de réduire les alertes inutiles sans dégrader la détection et améliorer l’allocation des ressources aux dossiers les plus importants.

`@02:05` Enfin, l’utilisation de modèles de Machine Learning nécessite une gouvernance spécifique.
`@02:12` Les données d’entraînement doivent être contrôlées, les performances évaluées et les limites du modèle documentées aussi.
`@02:21` Il faut noter aussi qu'il faut examiner l’explicabilité, les biais éventuels et les risques liés aux changements de comportement.

`@02:32` Un modèle qui produit par exemple un score élevé doit pouvoir fournir des éléments compréhensibles permettant à l’analyste de poursuivre son investigation.
`@02:42` La décision finale doit rester inscrite dans un processus de contrôle adapté, et ne pas être assimilée mécaniquement au résultat d’un algorithme.

`@02:54` Pour conclure cette réunion, retenons que la LCB-FT repose sur plusieurs composantes complémentaires.

`@03:03` La première est la connaissance du client, avec le KYC, l’identification du bénéficiaire effectif et l’évaluation du risque associé à la relation d’affaires.
