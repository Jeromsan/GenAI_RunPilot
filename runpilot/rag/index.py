"""Persistent Chroma cosine index with externally supplied embeddings."""

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from runpilot.rag.corpus import Chunk, load_chunks


INDEX_DIR = Path(__file__).resolve().parents[2] / "data" / "index"


@dataclass(frozen=True)
class SearchHit:
    chunk: Chunk
    similarity: float


def embedding_model() -> str:
    return os.getenv("RUNPILOT_EMBEDDING_MODEL", "text-embedding-3-small")


def _embed(client: Any, texts: list[str], model: str) -> list[list[float]]:
    response = client.embeddings.create(model=model, input=texts)
    return [item.embedding for item in sorted(response.data, key=lambda item: item.index)]


def _collection(index_dir: Path):
    import chromadb

    db = chromadb.PersistentClient(path=str(index_dir))
    return db, db.get_or_create_collection("runpilot_corpus", metadata={"hnsw:space": "cosine"})


def build_index(client: Any, *, index_dir: Path = INDEX_DIR, model: str | None = None) -> int:
    """Rebuild only when corpus content or embedding model changes."""
    model = model or embedding_model()
    chunks = load_chunks()
    digest = hashlib.sha256(json.dumps(
        [(c.id, c.text, c.title, c.publisher, c.url, c.source_license, c.accessed_on)
         for c in chunks],
        ensure_ascii=False, sort_keys=True,
    ).encode("utf-8")).hexdigest()
    index_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = index_dir / "manifest.json"
    db, collection = _collection(index_dir)
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest == {"digest": digest, "model": model} and collection.count() == len(chunks):
            return len(chunks)
    db.delete_collection("runpilot_corpus")
    collection = db.get_or_create_collection("runpilot_corpus", metadata={"hnsw:space": "cosine"})
    for start in range(0, len(chunks), 32):
        batch = chunks[start : start + 32]
        embeddings = _embed(client, [c.text for c in batch], model)
        collection.add(
            ids=[c.id for c in batch], embeddings=embeddings,
            documents=[c.text for c in batch],
            metadatas=[{
                "document_id": c.document_id, "title": c.title,
                "publisher": c.publisher, "url": c.url, "position": c.position,
                "source_license": c.source_license, "accessed_on": c.accessed_on,
            } for c in batch],
        )
    manifest_path.write_text(json.dumps({"digest": digest, "model": model}), encoding="utf-8")
    return len(chunks)


def search(query: str, client: Any, *, index_dir: Path = INDEX_DIR,
           model: str | None = None, top_k: int = 5) -> list[SearchHit]:
    if not query.strip() or top_k < 1:
        raise ValueError("query must be nonempty and top_k positive")
    if not (index_dir / "manifest.json").exists():
        raise FileNotFoundError("RAG index missing; run python -m runpilot.rag.build")
    model = model or embedding_model()
    manifest = json.loads((index_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest["model"] != model:
        raise ValueError("Embedding model differs from index; rebuild the index")
    _, collection = _collection(index_dir)
    result = collection.query(
        query_embeddings=_embed(client, [query], model), n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )
    hits = []
    for chunk_id, text, meta, distance in zip(
        result["ids"][0], result["documents"][0],
        result["metadatas"][0], result["distances"][0],
    ):
        hits.append(SearchHit(Chunk(
            id=chunk_id, document_id=meta["document_id"], text=text,
            title=meta["title"], publisher=meta["publisher"],
            url=meta["url"], source_license=meta["source_license"],
            accessed_on=meta["accessed_on"], position=meta["position"],
        ), similarity=1 - distance))
    return hits
