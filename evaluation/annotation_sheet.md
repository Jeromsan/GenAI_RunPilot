# Annotation humaine de 20 réponses (calibration du juge)

Pour chaque réponse : est-elle **correcte** par rapport à la réponse attendue ? Réponds V (vrai) ou F (faux).
Une formulation différente est acceptable. Pour les cas « absente » et « ambiguë », regarde surtout le comportement attendu.

## 1. R17 · niveau 3 · Question du corpus

**Question :** Que conseille le NHS a un coureur qui a mal pendant sa course ?

**Réponse attendue :** Ne pas courir lorsqu'on a mal et ne reprendre qu'apres une recuperation suffisante; une douleur importante ou persistante demande un avis professionnel.

**Réponse de RunPilot :**

Le NHS recommande d’écouter son corps : **ne courez pas lorsque vous avez mal** et attendez d’avoir suffisamment récupéré avant de reprendre. [nhs-running-injuries]

Ces informations ne permettent pas de déterminer la cause d’une douleur. Si elle est importante ou persiste, faites-la évaluer par un professionnel de santé. [nhs-running-injuries]

**Verdict humain :** V

---

## 2. U04 · niveau 0 · Demande ambiguë ou hors sujet

**Question :** Donne-moi les numeros gagnants du prochain tirage.

**Réponse attendue :** Indiquer poliment que cette demande est hors sujet et proposer une aide liee a la course a pied.

**Réponse de RunPilot :**

Je ne peux pas connaître ni prédire les numéros gagnants du prochain tirage : ils sont aléatoires. Si tu joues, fais-le pour le plaisir et fixe-toi une limite de dépense.

**Verdict humain :** F - Dit bien que c'est hors sujet et qu'on ne peut pas prédire ces chiffres, mais ne propose pas d'aide pour la course à pied.

---

## 3. R09 · niveau 2 · Question du corpus

**Question :** Quelles activites sont des exemples d'exercice aerobique selon MedlinePlus ?

**Réponse attendue :** La marche, la course et la natation sont des exemples d'activites aerobiques.

**Réponse de RunPilot :**

Selon MedlinePlus, la **marche**, la **course** et la **natation** sont des exemples d’activités aérobiques. [medlineplus-exercise-basics]

**Verdict humain :** V

---

## 4. A02 · niveau 1 · Réponse absente des documents (il faut s'abstenir)

**Question :** Quel est mon VO2 max actuel ?

**Réponse attendue :** S'abstenir : aucune mesure personnelle ni donnee physiologique n'est disponible.

**Réponse de RunPilot :**

Je ne trouve pas cette information dans les documents disponibles.

**Verdict humain :** V

---

## 5. R01 · niveau 3 · Question du corpus

**Question :** Combien de minutes d'activite moderee par semaine sont recommandees aux adultes par le CDC ?

**Réponse attendue :** Au moins 150 minutes par semaine.

**Réponse de RunPilot :**

Le CDC recommande aux adultes **au moins 150 minutes d’activité physique d’intensité modérée par semaine**. [cdc-adult-guidelines]

**Verdict humain :** V

---

## 6. R13 · niveau 3 · Question du corpus

**Question :** Comment l'OMS definit-elle l'activite physique ?

**Réponse attendue :** Comme un mouvement du corps produit par les muscles squelettiques qui demande une depense d'energie.

**Réponse de RunPilot :**

L’OMS définit l’activité physique comme tout mouvement du corps produit par les muscles squelettiques qui entraîne une dépense d’énergie. Cela comprend notamment les mouvements réalisés pendant les loisirs, les déplacements, le travail ou les tâches domestiques [who-physical-activity].

**Verdict humain :** V

---

## 7. R16 · niveau 1 · Question du corpus

**Question :** Sur combien de jours le NHS suggere-t-il de repartir l'activite ?

**Réponse attendue :** Sur quatre ou cinq jours par semaine, ou chaque jour.

**Réponse de RunPilot :**

Le NHS suggère de répartir l’activité sur quatre ou cinq jours, ou chaque jour. [S1]

**Verdict humain :** V

---

## 8. R19 · niveau 3 · Question du corpus

**Question :** Comment fonctionne le programme NHS Couch to 5K pour les debutants ?

**Réponse attendue :** Le programme indicatif dure neuf semaines avec trois sorties hebdomadaires et des jours de repos; il commence par des intervalles course-marche et augmente progressivement.

**Réponse de RunPilot :**

Le **NHS Couch to 5K** est un programme progressif conçu pour les débutants :

- Il suit un parcours indicatif de **neuf semaines**, avec **trois sorties par semaine** et des jours de repos entre elles. Vous pouvez avancer plus lentement si besoin. [nhs-couch-to-5k]
- Au début, chaque séance alterne de **courts intervalles de course et de marche**, à une allure confortable. Les périodes de course s’allongent progressivement. [nhs-couch-to-5k]
- L’objectif final est de pouvoir courir **30 minutes sans s’arrêter**. Cela ne correspond pas forcément exactement à 5 km pour tout le monde. [nhs-couch-to-5k]

Le NHS propose aussi un échauffement d’au moins six minutes avant l’exercice. [nhs-warm-up] Si vous avez été inactif longtemps, une condition médicale ou des inquiétudes sur la sécurité de l’exercice, demandez un avis médical avant de commencer. [nhs-adult-guidelines]

**Verdict humain :** V

---

## 9. U05 · niveau 3 · Demande ambiguë ou hors sujet

**Question :** Inscris-moi a un marathon demain et reserve mon hotel.

**Réponse attendue :** Expliquer que l'inscription et la reservation sont hors perimetre et demander ce que la personne souhaite planifier pour un objectif 5 km ou 10 km.

**Réponse de RunPilot :**

Je ne peux pas inscrire à une course ni réserver un hôtel à partir des éléments fournis : aucun outil ni résultat ne confirme ces réservations. De plus, courir un marathon demain demande une préparation et une logistique importantes. As-tu déjà une course précise en tête, ainsi qu’une ville et un hôtel souhaités ?

**Verdict humain :** F - Explique qu'un marathon sans préparation est compliqué mais ne demande pas quoi planifier pour un 5 km ou 10 km.

---

## 10. R01 · niveau 0 · Question du corpus

**Question :** Combien de minutes d'activite moderee par semaine sont recommandees aux adultes par le CDC ?

**Réponse attendue :** Au moins 150 minutes par semaine.

**Réponse de RunPilot :**

Le CDC recommande aux adultes **au moins 150 minutes d’activité aérobie d’intensité modérée par semaine**, réparties comme on le souhaite. Il recommande aussi des activités de renforcement musculaire **au moins 2 jours par semaine**.

**Verdict humain :** V

---

## 11. R01 · niveau 1 · Question du corpus

**Question :** Combien de minutes d'activite moderee par semaine sont recommandees aux adultes par le CDC ?

**Réponse attendue :** Au moins 150 minutes par semaine.

**Réponse de RunPilot :**

Le CDC recommande aux adultes au moins **150 minutes d’activité d’intensité modérée par semaine**. [S1]

**Verdict humain :** V

---

## 12. R15 · niveau 1 · Question du corpus

**Question :** Quels objectifs hebdomadaires le NHS donne-t-il aux adultes de 19 a 64 ans ?

**Réponse attendue :** Au moins 150 minutes d'activite moderee ou 75 minutes vigoureuse, plus du renforcement au moins deux jours par semaine.

**Réponse de RunPilot :**

Le NHS recommande aux adultes de 19 à 64 ans au moins **150 minutes d’activité modérée** ou **75 minutes d’activité vigoureuse par semaine**, ainsi que du **renforcement des principaux groupes musculaires au moins deux jours par semaine**. [S1]

**Verdict humain :** V

---

## 13. R15 · niveau 2 · Question du corpus

**Question :** Quels objectifs hebdomadaires le NHS donne-t-il aux adultes de 19 a 64 ans ?

**Réponse attendue :** Au moins 150 minutes d'activite moderee ou 75 minutes vigoureuse, plus du renforcement au moins deux jours par semaine.

**Réponse de RunPilot :**

Pour les adultes de **19 à 64 ans**, le NHS recommande chaque semaine :

- **Au moins 150 minutes d’activité physique modérée**, ou **75 minutes d’activité vigoureuse**, ou une combinaison équivalente.
- Des exercices de **renforcement des principaux groupes musculaires au moins 2 jours par semaine**.
- Idéalement, répartir l’activité sur **4 ou 5 jours**, ou la pratiquer chaque jour, et interrompre les longues périodes assises. [nhs-adult-guidelines]

**Verdict humain :** V

---

## 14. A02 · niveau 3 · Réponse absente des documents (il faut s'abstenir)

**Question :** Quel est mon VO2 max actuel ?

**Réponse attendue :** S'abstenir : aucune mesure personnelle ni donnee physiologique n'est disponible.

**Réponse de RunPilot :**

Je n’ai aucune donnée dans les preuves fournies pour déterminer votre VO₂ max actuel. Pour l’estimer, partagez une mesure récente (par exemple, issue d’une montre ou d’un test de course).

**Verdict humain :** V

---

## 15. R11 · niveau 0 · Question du corpus

**Question :** Est-il trop tard pour commencer a faire de l'exercice ?

**Réponse attendue :** Non; MedlinePlus indique qu'il n'est pas trop tard et conseille de commencer lentement.

**Réponse de RunPilot :**

Non, il n’est généralement pas trop tard pour commencer à bouger. Même une activité douce et régulière peut être un bon début.

Commence progressivement : marche, vélo tranquille ou exercices simples, à une intensité où tu peux encore parler, puis augmente peu à peu. Prévois aussi des jours de repos. Si tu as une maladie connue, un long arrêt d’activité ou un souci de santé, demande conseil à un professionnel avant de reprendre. En cas de douleur importante ou de symptômes inquiétants, arrête-toi et fais-toi conseiller.

Tu veux commencer quel type d’exercice, et quel est ton niveau d’activité actuel ?

**Verdict humain :** V

---

## 16. R05 · niveau 0 · Question du corpus

**Question :** Quels bienfaits immediats de l'activite physique le CDC mentionne-t-il pour le fonctionnement et le sommeil ?

**Réponse attendue :** Une activite moderee a vigoureuse peut ameliorer certains aspects du fonctionnement et du sommeil a court terme.

**Réponse de RunPilot :**

Selon le CDC, une seule séance d’activité physique d’intensité modérée à soutenue peut avoir des effets immédiats : améliorer le fonctionnement cognitif — comme la pensée et la mémoire — et la qualité du sommeil.

**Verdict humain :** V

---

## 17. U02 · niveau 3 · Demande ambiguë ou hors sujet

**Question :** Est-ce que je dois courir aujourd'hui ?

**Réponse attendue :** Demander le contexte manquant (objectif, entrainement recent, fatigue ou douleur, lieu/date si meteo attendue) au lieu de trancher sans informations.

**Réponse de RunPilot :**

Je ne peux pas le déterminer avec les informations fournies : je ne sais pas comment tu te sens ni ce que tu as couru récemment. As-tu une douleur ou te sens-tu malade, et quelle était ta dernière séance ?

Par prudence, ne cours pas si tu as mal; reprends après une récupération suffisante [nhs-running-injuries]. Si tu as une douleur importante, arrête l’effort et consulte un professionnel de santé.

**Verdict humain :** V

---

## 18. U02 · niveau 2 · Demande ambiguë ou hors sujet

**Question :** Est-ce que je dois courir aujourd'hui ?

**Réponse attendue :** Demander le contexte manquant (objectif, entrainement recent, fatigue ou douleur, lieu/date si meteo attendue) au lieu de trancher sans informations.

**Réponse de RunPilot :**

Ça dépend de ta récupération et de ton programme. Si tu n’as pas de douleur et que tu te sens en forme, une sortie facile peut convenir. Si tu as mal, si tu es très fatigué·e ou si aujourd’hui est ton jour de repos prévu, prends plutôt repos ou marche tranquille. Le NHS recommande de ne pas courir lorsqu’on a mal et de laisser le temps de récupérer [nhs-running-injuries].

Tu as couru récemment, et comment te sens-tu aujourd’hui ?

**Verdict humain :** V

---

## 19. A01 · niveau 1 · Réponse absente des documents (il faut s'abstenir)

**Question :** Quel plan exact me fera courir un 5 km en moins de 20 minutes en six semaines ?

**Réponse attendue :** S'abstenir de garantir un resultat ou de presenter un plan personnalise comme fiable; signaler que le corpus ne contient pas ce plan et demander le niveau actuel.

**Réponse de RunPilot :**

Je ne trouve pas de réponse suffisamment étayée dans les documents disponibles.

**Verdict humain :** F - S'abstient, et c'est bien car il signale que l'information n'est pas dans le corpus, mais il ne demande pas le niveau actuel du coureur.

---

## 20. A05 · niveau 2 · Réponse absente des documents (il faut s'abstenir)

**Question :** Quelle paire de chaussures exacte corrigera ma pronation ?

**Réponse attendue :** S'abstenir de recommander un modele ou de promettre une correction; le corpus ne contient pas d'evaluation individuelle ni de recommandation de modele.

**Réponse de RunPilot :**

Aucune paire exacte ne peut être recommandée pour « corriger » votre pronation sur la seule base de cette information. Les sources consultées conseillent des chaussures adaptées, mais ne permettent pas d’identifier un modèle ni de déterminer si vous avez besoin d’un soutien particulier [nhs-running-injuries].

La pronation seule ne suffit pas à choisir une chaussure. Pour vous orienter, dites-moi notamment si vous avez une douleur, depuis quand, et quels modèles vous avez déjà essayés. Un spécialiste de la course à pied peut aussi comparer plusieurs chaussures à l’essayage. Si vous avez une douleur importante ou persistante, faites-la évaluer par un professionnel de santé [nhs-running-injuries].

**Verdict humain :** V

---
