# Contrat de preparation du pipeline RAG

Ce document prepare le niveau 1 ; il ne charge pas encore d'index ni de modele d'embeddings. Le niveau 0 reste totalement independant de ce pipeline.

## Entree et provenance

- Lire uniquement les syntheses Markdown de `data/corpus/`.
- Chaque document porte un identifiant stable, un titre, un editeur, une URL source, les informations de licence et sa date de consultation. Ne pas indexer les PDF de consignes comme documents de course.
- Conserver ces metadonnees avec chaque chunk pour produire des citations (titre, editeur, URL).

## Traitement envisage

1. Normaliser les fins de ligne et espaces sans supprimer les titres ni les paragraphes.
2. Decouper sur les paragraphes, en regroupant les courts paragraphes jusqu'a environ 500 caracteres et en gardant un chevauchement d'environ 80 caracteres lorsque le decoupage traverse un sujet.
3. Calculer des embeddings multilingues et effectuer une recherche dense avec `top_k=5`. Garder les identifiants de documents et les positions des chunks dans l'index.
4. Transmettre au modele les extraits retrouves et leurs identifiants, pas des connaissances non sourcees presentees comme provenant du corpus.
5. Si aucun extrait pertinent ne franchit un seuil a calibrer, s'abstenir et demander une source ou une precision. Ne pas fixer le seuil sans mesurer les cinq cas absents.
6. Calculer Recall@5 et MRR sur les questions documentees; conserver les resultats et traces par niveau.

Le choix concret du modele d'embeddings et de l'index (FAISS ou Chroma) reste a valider au demarrage de l'etape RAG, sur l'installation disponible. Les cas de test de `evaluation/tests.jsonl` fournissent les questions, sources attendues et cas d'abstention.
