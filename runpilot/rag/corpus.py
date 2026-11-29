"""Load the original summaries while preserving source provenance."""

import json
import re
from dataclasses import dataclass
from pathlib import Path


CORPUS_DIR = Path(__file__).resolve().parents[2] / "data" / "corpus"


@dataclass(frozen=True)
class Chunk:
    id: str
    document_id: str
    text: str
    title: str
    publisher: str
    url: str
    source_license: str
    accessed_on: str
    position: int


def _body(markdown: str) -> str:
    normalized = markdown.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"^---\n.*?\n---\n", "", normalized, count=1, flags=re.S).strip()


def _split(text: str, size: int = 500, overlap: int = 80) -> list[str]:
    if not 0 <= overlap < size:
        raise ValueError("overlap must be smaller than size")
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text)]
    paragraphs = [p for p in paragraphs if p]
    pieces: list[str] = []
    for paragraph in paragraphs:
        if len(paragraph) <= size:
            pieces.append(paragraph)
        else:
            step = size - overlap
            pieces.extend(paragraph[start : start + size] for start in range(0, len(paragraph), step))
    chunks: list[str] = []
    current = ""
    for piece in pieces:
        if current and len(current) + len(piece) + 2 > size:
            chunks.append(current)
            current = current[-overlap:] + " " + piece if overlap else piece
        else:
            current = f"{current}\n\n{piece}".strip()
    if current:
        chunks.append(current)
    return chunks


def load_chunks(corpus_dir: Path = CORPUS_DIR) -> list[Chunk]:
    sources = json.loads((corpus_dir / "SOURCES.json").read_text(encoding="utf-8"))
    catalog = {source["id"]: source for source in sources}
    if len(catalog) != len(sources):
        raise ValueError("Duplicate source IDs")
    documents = {path.stem: path for path in corpus_dir.glob("*.md")}
    if documents.keys() != catalog.keys():
        raise ValueError("Corpus documents and source catalog do not match")
    chunks: list[Chunk] = []
    for document_id, path in sorted(documents.items()):
        source = catalog[document_id]
        for position, text in enumerate(_split(_body(path.read_text(encoding="utf-8")))):
            chunks.append(Chunk(
                id=f"{document_id}:{position}", document_id=document_id, text=text,
                title=source["title"], publisher=source["publisher"],
                url=source["url"], source_license=source["source_license"],
                accessed_on=source["accessed_on"], position=position,
            ))
    return chunks
