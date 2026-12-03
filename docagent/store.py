"""In-memory document store: documents, search index and cached extractions."""

from __future__ import annotations

from pathlib import Path

from .extract import Extraction, extract
from .index import BM25Index, Hit
from .ingest import Document, chunk_document, load_document
from .llm import LLM

SAMPLES_DIR = Path(__file__).resolve().parents[1] / "data" / "samples"
SUPPORTED = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}


class DocumentStore:
    def __init__(self) -> None:
        self.docs: dict[str, Document] = {}
        self.index = BM25Index()
        self._extractions: dict[tuple[str, str], Extraction] = {}

    def add(self, path: str | Path, llm: LLM | None = None) -> Document:
        """Ingest a file. With an LLM, scanned pages are transcribed by it."""
        path = Path(path)
        if path.suffix.lower() not in SUPPORTED:
            raise ValueError(f"Unsupported file type: {path.suffix}")
        doc = load_document(path, ocr=llm.transcribe if llm else None)
        if doc.doc_id in self.docs:
            self.remove(doc.doc_id)
        self.docs[doc.doc_id] = doc
        self.index.add(chunk_document(doc))
        return doc

    def add_samples(self) -> list[Document]:
        return [self.add(p) for p in sorted(SAMPLES_DIR.glob("*.pdf"))]

    def remove(self, doc_id: str) -> None:
        self.docs.pop(doc_id, None)
        self.index.remove_doc(doc_id)
        self._extractions = {k: v for k, v in self._extractions.items() if k[0] != doc_id}

    def resolve(self, name: str | None) -> Document | None:
        """Find a document by exact id or a forgiving partial match (LLMs abbreviate names)."""
        if not name:
            return None
        if name in self.docs:
            return self.docs[name]
        low = name.lower().strip()
        matches = [d for k, d in self.docs.items() if low in k.lower() or k.lower().startswith(low.rsplit(".", 1)[0])]
        return matches[0] if len(matches) == 1 else None

    def search(self, query: str, k: int = 5, doc_id: str | None = None) -> list[Hit]:
        return self.index.search(query, k=k, doc_id=doc_id)

    def extraction(self, doc_id: str, llm: LLM | None = None) -> Extraction:
        key = (doc_id, llm.name if llm else "heuristic")
        if key not in self._extractions:
            self._extractions[key] = extract(self.docs[doc_id], llm)
        return self._extractions[key]

    def listing(self) -> list[dict]:
        from .extract import classify

        return [
            {"document": d.doc_id, "pages": len(d.pages), "language": d.lang, "type": classify(d),
             "ocr_pages": sum(p.ocr for p in d.pages)}
            for d in self.docs.values()
        ]
