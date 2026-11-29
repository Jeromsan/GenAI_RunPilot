# RunPilot AI — synthèse d'extension (semaine 4)

## 1. Architecture et choix

RunPilot utilise quatre niveaux distincts. N0 appelle directement un modèle
avec un prompt de coach. N1 recherche cinq extraits Chroma indexés depuis dix
documents sourcés. N2 utilise une boucle bornée avec trois outils JSON et
demande une confirmation avant l'export calendrier. N3 ajoute une étape
Plan-and-Execute déterministe : la requête produit des étapes nommées,
leurs dépendances et leurs arguments, puis les outils sont exécutés dans l'ordre.

Le calcul d'allure, la météo et la validation du calendrier sont Python;
aucune sortie du modèle n'est autorisée à contourner les validations métier.
Le journal JSONL commun conserve niveau, état, étapes, outils, latence et
tokens sans texte privé de conversation.

## 2. Résultats disponibles

La campagne hebdomadaire du 24 novembre sur N0, N1 et N2 a traité les 40 cas.
Elle a obtenu Recall@5 = 1,00 et MRR = 0,975 pour N1, abstention N1 = 4/5,
taux de tâches N2 = 10/10 et pass³ N2 = 10/10. Ces valeurs vérifient surtout
la récupération et les actions finales par code.

N3 est mesuré par le même script `python eval.py`, avec les mêmes cas,
résultats bruts, latences, compteurs de tokens, coût estimé et pass³.
L'exactitude littéraire des réponses reste une annotation humaine, pas un
jugement automatique.

## 3. Comparaison attendue

| Niveau | Gain visé | Coût/risque |
|---|---|---|
| N0 | Référence simple | Pas de vérification ni citation |
| N1 | Réponse sourcée | Recherche et abstention à calibrer |
| N2 | Boucle adaptative et outils | Plus d'appels LLM, erreurs possibles |
| N3 | Plan visible et exécution ordonnée | Héritage des limites N2, plan heuristique |

## 4. Cinq échecs à analyser

1. Une question absente peut être conservatrice ou correctement abstente selon
   le seuil RAG; examiner les top-k et ne pas modifier uniquement pour un cas.
2. Une demande météo hors plage ou avec coordonnées invalides doit échouer sans
   inventer de résultat.
3. Un calendrier sans fuseau peut être converti en UTC assumé et doit rester
   visible avant confirmation.
4. Une date ou une durée mal écrite peut empêcher le plan et demander une
   clarification plutôt que deviner.
5. Un modèle peut omettre une commande de calendrier; le rappel N2 ou le plan
   déterministe N3 doit rendre cette omission visible.

## 5. Limites et coûts

Le plan N3 est actuellement déterministe à partir de motifs de requête :
il n'est pas un planificateur généraliste. Les tarifs API sont optionnels
et les coûts d'embeddings ne sont pas estimés. L'évaluation humaine des
réponses reste nécessaire. Les données personnelles ne sont pas enregistrées
dans les traces; les clés restent dans `.env`.
