# RunPilot AI : un coach de course à pied en quatre niveaux

**Projet IA générative 2026** · ECE Paris · Dr. Issam Falih · Parcours Texte

**Équipe :** Jeromsan JUDES RAMESH, Merwane KHELOUFI, Yvan FEUGANG

RunPilot aide des coureurs débutants et intermédiaires à préparer un 5 km ou un 10 km.
Il répond aux questions d'entraînement à partir de guides publics sourcés, calcule une allure,
consulte la météo d'une sortie et prépare des séances au format `.ics`, qui ne sont exportées
qu'après confirmation de l'utilisateur.

## Livrables

| Livrable demandé | Où le trouver |
|---|---|
| 1 · Code source (README, `requirements.txt`, `.env.example`, aucune clé) | ce dépôt ; `python eval.py` reproduit le tableau de résultats |
| 2 · Protocole de test et résultats (tests, résultats bruts par niveau, traces) | [`evaluation/tests.jsonl`](evaluation/tests.jsonl) et [`evaluation/results/`](evaluation/results/) |
| 3 · Rapport PDF (4 pages) | [`evaluation/rapport/rapport.pdf`](evaluation/rapport/rapport.pdf) |
| 4 · Vidéo de démonstration (3 à 5 min) | [vidéo sur Google Drive](https://drive.google.com/file/d/1Bp5kh2lEAoW6LNiSeGk5SVr0WEmVpH9M/view?usp=sharing) |

## Résultats (campagne finale du 29 novembre 2026)

| Niveau | Recall@5 | Exactitude (20) | Fidélité | Abstention (5) | Ambigus (5) | Tâches (10) | pass^3 | Appels LLM | Tokens / requête | Latence |
|---|---|---|---|---|---|---|---|---|---|---|
| N0 · LLM seul | — | 95 % | — | 100 % | 60 % | — | — | 1,0 | 579 | 2,7 s |
| N1 · RAG | 1,00 | 95 % | 95 % | 80 % | 20 % | — | — | 0,9 | 794 | 2,4 s |
| N2 · Agent ReAct | 1,00 | 100 % | 65 % | 80 % | 40 % | 100 % | 100 % | 2,2 | 2 494 | 3,5 s |
| N3 · ReWOO | 1,00 | 95 % | 85 % | 100 % | 60 % | 100 % | 90 % | 2,1 | 2 309 | 3,8 s |

Sur les seules tâches multi-étapes, le N3 fait 2,3 appels LLM contre 3,1 pour le N2 (−26 %),
avec 8 % de tokens en moins, mais une latence plus élevée (7,1 s contre 5,7 s). L'analyse
complète, dont cinq échecs, est dans le rapport. Tableau source :
[`evaluation/results/final-20261129T192142Z-table.md`](evaluation/results/final-20261129T192142Z-table.md).

## Les quatre niveaux

| Niveau | Ce qu'il fait | Fichier |
|---|---|---|
| N0 · LLM seul | Prompt de coach soigné, sans documents ni outils. Référence à battre. | `runpilot/level0.py` |
| N1 · RAG | Recherche dense (Chroma, `text-embedding-3-small`) sur 10 guides sourcés, réponse qui cite [S1]…, abstention sous un seuil de similarité. | `runpilot/level1.py`, `runpilot/rag/` |
| N2 · Agent (ReAct) | Boucle bornée (6 tours, 8 appels d'outils) avec 4 outils décrits en schéma JSON. Les erreurs d'outils sont renvoyées au modèle. | `runpilot/agent.py` |
| N3 · Plan-and-Execute (ReWOO) | Un appel LLM écrit tout le plan en JSON ; Python le valide puis l'exécute (outils indépendants en parallèle) ; un second appel rédige la réponse. | `runpilot/planner.py` |

## Outils (N2 et N3)

| Outil | Effet | Règles vérifiées par du code |
|---|---|---|
| `search_corpus(query)` | lecture | réutilise l'index et le seuil d'abstention du N1 |
| `calculate_pace(distance_km, duration_seconds)` | lecture | valeurs positives, finies, dans une plage plausible |
| `get_weather(latitude, longitude, date)` | lecture (API Open-Meteo) | coordonnées valides, date dans les 16 jours de prévision |
| `create_calendar_ics(sessions)` | **écriture, irréversible** | séances datées avec fuseau, fin après début ; **aucun export sans confirmation** |

`create_calendar_ics` ne fait qu'un aperçu (état `pending_confirmation`). Le fichier `.ics`
n'est produit qu'après le clic « Confirmer » dans l'interface (`confirm_calendar` /
`confirm_plan_calendar`). Si un calendrier est demandé et que le modèle l'oublie, une règle
métier commune relance l'agent (N2) ou refuse le plan (N3).

## Composants écrits sans framework

La boucle de l'agent N2, la validation et l'exécution du plan N3, le juge LLM
(`runpilot/judge.py`) et tout le calcul des métriques (`eval.py`) utilisent seulement le
client OpenAI et la bibliothèque standard. Chroma ne sert qu'au stockage des vecteurs.

## Installation

Python 3.10 ou plus récent.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows : .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cp .env.example .env               # puis renseigner OPENAI_API_KEY
python -m runpilot.rag.build       # construit l'index Chroma dans data/index/
```

Aucune clé n'est versionnée : `.env` est dans `.gitignore`.

## Utilisation

```bash
streamlit run app.py               # interface : choix du niveau 0 à 3
python -m pytest -q                # 45 tests, sans appel API (LLM simulé)
```

L'interface affiche la réponse, les sources citées ou consultées, le plan du N3, l'aperçu
des séances avec le bouton de confirmation, puis le détail de l'exécution : étapes, outils
et arguments, appels LLM, tokens, durée et coût estimé.
Chaque exécution est tracée dans `results/runs.jsonl` (niveau, étapes, outils, arguments,
tokens, latence), sans le texte des conversations.

## Évaluation : `python eval.py`

Une seule commande reproduit le tableau du rapport. Elle lance les 40 cas de
`evaluation/tests.jsonl` sur les quatre niveaux, refait deux fois les 10 tâches
multi-étapes pour N2 et N3 (pass^3), appelle le juge, puis écrit dans `evaluation/results/` :
les résultats bruts (`final-*.jsonl`, avec les étapes et outils de chaque exécution), le
résumé (`*-summary.json`) et le tableau (`*-table.md`).

| Type de cas | Nombre | Mesure |
|---|---|---|
| Réponse dans les documents | 20 | Recall@5 et MRR de la recherche, exactitude et fidélité aux sources (juge LLM) |
| Réponse absente des documents | 5 | abstention correcte (juge LLM) |
| Tâches multi-étapes | 10 | état final et actions vérifiés par du code (`task_success`), pass^3 |
| Ambiguës ou hors sujet | 5 | question de précision, consigne de sécurité ou recentrage (juge LLM) |

Coût : appels LLM, tokens et latence par requête, plus une comparaison N2/N3 sur les
seules tâches multi-étapes. Options : `--levels 2,3`, `--limit 5`, `--no-judge`,
`--retrieval-only`. La campagne complète fait environ 500 appels API (une vingtaine de minutes).

**Calibration du juge** sur 20 réponses annotées à la main :

```bash
python evaluation/calibrate_judge.py --make-template evaluation/results/final-XXXX.jsonl
# remplir "human_correct": true/false dans evaluation/judge_annotations.jsonl
python evaluation/calibrate_judge.py      # accord et kappa de Cohen
```

Calibration faite sur la campagne finale : le juge donne le même verdict que l'annotation
humaine sur les 20 réponses (kappa de Cohen = 1,0), sur un petit échantillon (3 réponses fausses). Voir
[`evaluation/annotation_sheet.md`](evaluation/annotation_sheet.md) (lecture humaine),
`evaluation/judge_annotations.jsonl` et `evaluation/results/judge_calibration.json`.

Les dates météo des cas M03, M04, M06 et M08 ont été décalées au 3, 5 et 6 décembre 2026,
car Open-Meteo ne fournit que les 16 prochains jours. Pour relancer plus tard, décaler ces
dates de nouveau.

### Historique des campagnes (`evaluation/results/`)

- `week3-20261124…` : N0, N1, N2 (ancienne version, sans outil de recherche pour l'agent).
- `v1-final-20261129…` : N0 à N3 ; le N3 oubliait l'étape calendrier dans 6 tâches sur 10.
  Cause analysée dans le rapport, corrigée par la règle métier commune.
- `final-20261129T192142Z…` : campagne finale utilisée dans le rapport (résultats bruts,
  résumé, tableau et 200 traces JSONL).

## Corpus

Dix synthèses originales (CDC, NHS, OMS, MedlinePlus) dans `data/corpus/`, avec leurs
sources et conditions de réutilisation dans `data/corpus/SOURCES.json`. Découpage en
morceaux de 500 caractères avec 80 de recouvrement : les documents sont courts, ce
découpage garde une idée par morceau. Les conseils sont généraux et ne remplacent pas un
avis médical.

## Structure

```
app.py                  interface Streamlit
eval.py                 évaluation complète (tableau du rapport)
runpilot/               niveaux 0 à 3, outils, RAG, juge, journal JSONL
evaluation/             tests.jsonl, résultats et traces, calibration du juge, rapport PDF
data/corpus/            corpus sourcé
tests/                  tests unitaires (pytest)
```
