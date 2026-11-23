# RunPilot AI

RunPilot AI est un coach de course a pied pedagogique pour coureurs debutants et intermediaires. Le projet progresse par niveaux mesurables : LLM seul (N0), RAG (N1), agent avec outils (N2), puis planification structuree (N3).

## Socle disponible

Le socle de la première semaine fournit :

- N0, un coach sans documents ni outils, via une API compatible OpenAI.
- Une configuration par variables d'environnement et un exemple de fichier `.env`.
- Un journal JSONL commun contenant les metadonnees d'execution, sans enregistrer le texte des conversations.
- Un corpus de dix syntheses originales avec leurs sources et conditions de reutilisation.
- Le jeu de protocole de 40 cas : 20 questions documentees, 5 absences, 10 taches multi-etapes et 5 cas ambigus ou hors sujet.
- Le corpus et le contrat initial du pipeline RAG.

La semaine 2 ajoute le RAG N1, les trois outils déterministes, une interface simple et
une première évaluation N0/N1. La boucle agentique N2 et l'extension N3 restent à venir.
N0 ne consulte ni le corpus ni des services externes.

## Installation

Python 3.11 ou plus recent est recommande.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Renseignez `OPENAI_API_KEY` dans `.env`. Le fournisseur doit exposer l'API Chat Completions compatible OpenAI ; `OPENAI_BASE_URL` permet de configurer un point de terminaison compatible. N'ajoutez jamais de cle au depot.

## Utilisation du niveau 0

```python
from runpilot.level0 import generate_response

result = generate_response("Comment commencer a courir progressivement ?")
print(result.text)
print(f"Latence : {result.latency_ms:.0f} ms")
```

Les traces sont ajoutees a `results/runs.jsonl` par defaut (modifiable avec `RUNPILOT_JOURNAL_PATH`). Elles consignent le niveau, le modele, les etapes, les outils et les mesures de tokens/latence disponibles, mais pas les questions ni les reponses. Toute erreur de configuration, d'API ou d'ecriture du journal est remontee explicitement.

## Corpus et evaluation

- Sources et conditions de reutilisation : [`data/corpus/SOURCES.json`](data/corpus/SOURCES.json).
- Syntheses originales pour le RAG : [`data/corpus/`](data/corpus/).
- Cas et reponses attendues : [`evaluation/tests.jsonl`](evaluation/tests.jsonl).
- Contrat de pipeline : [`runpilot/rag/README.md`](runpilot/rag/README.md).

Les textes du corpus sont des syntheses redigees pour ce projet, pas des copies des pages source. Verifiez les conditions des sources avant toute redistribution. Les informations d'entrainement sont generales et ne remplacent pas un avis medical ; en cas de douleur ou de probleme de sante, demandez conseil a un professionnel.

## Tests

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

## Semaine 2 : RAG, interface et mesures

Après installation et configuration de la clé API :

```powershell
python -m runpilot.rag.build
streamlit run app.py
python eval.py --retrieval-only
python eval.py
```

L'index Chroma est conservé dans `data/index/` et les résultats bruts JSONL
et résumés JSON dans `results/` (ignorés par Git). `python eval.py` exécute les
40 cas sur N0 et N1 ; cela consomme des appels API. Les scores Recall@5 et MRR
portent sur les 20 questions documentées. L'exactitude et la fidélité des
réponses nécessitent encore une annotation humaine. Le seuil d'abstention RAG
est provisoire et configurable dans `.env`.

Le tarif du fournisseur peut être indiqué via `RUNPILOT_INPUT_USD_PER_1M` et
`RUNPILOT_OUTPUT_USD_PER_1M`. L'interface affiche alors une estimation du
coût des réponses LLM ; les embeddings sont hors de cette estimation.

Les outils Python sont importables depuis `runpilot.tools` :
`calculate_pace(distance_km, duration_seconds)`,
`get_weather(latitude, longitude, date)` et
`create_calendar_ics(sessions, confirmed=True)`. Ce dernier renvoie le contenu
ICS après une confirmation explicite ; il n'écrit pas de fichier de lui-même.
Le branchement de ces outils à un agent fait partie de la semaine 3.
