"""BM25 retrieval over page chunks.

Why BM25 and not embeddings? Free-tier Gemini quotas are small, and every
embedding call spends them. BM25 with Arabic-aware normalisation runs locally
for free, is fast on CPU-only Spaces, and works well on invoices and contracts,
which are full of exact tokens (invoice numbers, amounts, party names).
Cross-language questions (English question, Arabic document) are handled by
the agent, which is told to search in both languages.
"""

from __future__ import annotations

from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from .ingest import Chunk
from .text import tokenize


@dataclass
class Hit:
    chunk: Chunk
    score: float


class BM25Index:
    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self._bm25: BM25Okapi | None = None

    def add(self, chunks: list[Chunk]) -> None:
        self.chunks.extend(chunks)
        self._rebuild()

    def remove_doc(self, doc_id: str) -> None:
        self.chunks = [c for c in self.chunks if c.doc_id != doc_id]
        self._rebuild()

    def _rebuild(self) -> None:
        corpus = [tokenize(c.text) for c in self.chunks]
        self._bm25 = BM25Okapi(corpus) if corpus else None

    def search(self, query: str, k: int = 5, doc_id: str | None = None) -> list[Hit]:
        if self._bm25 is None:
            return []
        q = tokenize(query)
        if not q:
            return []
        scores = self._bm25.get_scores(q)
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        hits: list[Hit] = []
        seen: set[tuple[str, int]] = set()
        for i in order:
            c = self.chunks[i]
            if scores[i] <= 0 or (doc_id and c.doc_id != doc_id):
                continue
            # Overlapping chunks of the same page add little; keep the best one.
            key = (c.doc_id, c.page)
            if key in seen:
                continue
            seen.add(key)
            hits.append(Hit(c, float(scores[i])))
            if len(hits) >= k:
                break
        return hits
