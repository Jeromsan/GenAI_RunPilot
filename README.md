# RunPilot AI

RunPilot AI est un coach de course a pied pedagogique pour coureurs debutants et intermediaires. Le projet progresse par niveaux mesurables : LLM seul (N0), RAG (N1), agent avec outils (N2), puis planification structuree (N3).

## Socle disponible

Cette premiere etape fournit :

- N0, un coach sans documents ni outils, via une API compatible OpenAI.
- Une configuration par variables d'environnement et un exemple de fichier `.env`.
- Un journal JSONL commun contenant les metadonnees d'execution, sans enregistrer le texte des conversations.
- Un corpus de neuf syntheses originales avec leurs sources et conditions de reutilisation.
- Le jeu de protocole de 40 cas : 20 questions documentees, 5 absences, 10 taches multi-etapes et 5 cas ambigus ou hors sujet.
- Le contrat de preparation du pipeline RAG.

Les niveaux N1 a N3, l'interface et les outils seront ajoutes dans les etapes suivantes du plan. N0 ne consulte ni le corpus ni des services externes.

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
