# Pipeline RAG (niveau 1)

`python -m runpilot.rag.build` lit uniquement les dix synthèses Markdown de
`data/corpus/`, les découpe en extraits avec provenance, produit des embeddings
via `RUNPILOT_EMBEDDING_MODEL` et crée un index Chroma persistant dans
`data/index/`. L'index est reconstruit si le corpus ou le modèle change.

`runpilot.rag.index.search` effectue une recherche dense top‑5 en similarité
cosinus. `runpilot.level1.answer` applique un seuil configurable
(`RUNPILOT_RAG_MIN_SIMILARITY`, 0,40 par défaut), transmet les extraits au LLM,
vérifie les marqueurs de citation et s'abstient en l'absence de source exploitable.
Le seuil est provisoire : il doit être calibré sur des questions indépendantes
avant de conclure sur la qualité de l'abstention.

`python eval.py --retrieval-only` calcule Recall@5 et MRR sur les 20 questions
documentées. `python eval.py` ajoute les réponses N0/N1, les traces et les
mesures de tokens/latence. La fidélité des réponses requiert une revue humaine.
