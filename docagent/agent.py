"""The question-answering agent: an LLM with tools over the document store.

Loop: the model decides which tool to call (search, read a page, pull extracted
fields), we run the tool and return the result, and repeat until it answers or
the step budget runs out. The final answer must cite pages as [file.pdf p.N].
We then check every citation against the pages the tools actually returned, so
the UI can flag a citation the model made up.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from .llm import LLM, LLMError, ToolCall, ToolSpec
from .store import DocumentStore
from .text import detect_language

SYSTEM_PROMPT = """You are a document analyst for invoices and contracts written in English and Arabic.
Answer ONLY from the documents, using the tools. Never use outside knowledge for facts about the documents.

How to work:
1. Use search_documents to find relevant passages. Documents may be in Arabic even when the question is
   in English (and the other way round), so search with keywords in BOTH languages, e.g.
   "termination notice" and "إنهاء العقد إشعار". Search terms are matched by keyword, so prefer short, specific terms.
2. Use read_page when a snippet is cut off or you need the surrounding context.
3. Use extract_fields for the standard fields of one invoice or contract (totals, dates, parties, law, ...).
4. When comparing or totalling across documents, gather each value first, then do the arithmetic step by step.

Answer rules:
- Reply in the language of the question.
- Every factual statement must end with a citation in exactly this form: [file_name.pdf p.N]
  (one page per bracket; use the exact file name from the tools).
- Quote short key phrases from Arabic documents in Arabic and give the English meaning when replying in English.
- If the documents do not contain the answer, say so plainly. Do not guess.
"""

TOOLS = [
    ToolSpec("list_documents", "List the loaded documents with type, language and page count.",
             {"type": "object", "properties": {}}),
    ToolSpec("search_documents", "Keyword search (BM25) over all documents or one document. Returns the best passages with file name and page.",
             {"type": "object", "properties": {
                 "query": {"type": "string", "description": "Keywords, in English or Arabic"},
                 "document": {"type": "string", "description": "Optional file name to search within"},
                 "top_k": {"type": "integer", "description": "Number of passages, default 4"}},
              "required": ["query"]}),
    ToolSpec("read_page", "Return the full text of one page of a document.",
             {"type": "object", "properties": {
                 "document": {"type": "string"}, "page": {"type": "integer", "description": "1-based page number"}},
              "required": ["document", "page"]}),
    ToolSpec("extract_fields", "Return the key fields of an invoice or contract, each with the page it was found on.",
             {"type": "object", "properties": {"document": {"type": "string"}}, "required": ["document"]}),
]

CITATION_RE = re.compile(r"\[([^\[\]\n]+?\.(?:pdf|png|jpe?g|webp|tiff?))[,:]?\s*(?:p\.|page|pp\.|ص)\s*(\d+)\]", re.IGNORECASE)


@dataclass
class Citation:
    document: str
    page: int
    verified: bool  # the page exists and a tool returned it during this run
    snippet: str = ""


@dataclass
class Step:
    tool: str
    args: dict[str, Any]
    summary: str


@dataclass
class Answer:
    text: str
    citations: list[Citation] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    mode: str = "agent"

    @property
    def all_verified(self) -> bool:
        return bool(self.citations) and all(c.verified for c in self.citations)


class DocAgent:
    def __init__(self, store: DocumentStore, llm: LLM | None = None, max_steps: int = 6):
        self.store = store
        self.llm = llm
        self.max_steps = max_steps

    # -- tools ---------------------------------------------------------------
    def _run_tool(self, call: ToolCall, seen: set[tuple[str, int]]) -> tuple[Any, str]:
        a = call.args
        if call.name == "list_documents":
            docs = self.store.listing()
            return docs, f"{len(docs)} documents"

        if call.name == "search_documents":
            doc = self.store.resolve(a.get("document")) if a.get("document") else None
            if a.get("document") and doc is None:
                return {"error": f"Unknown document '{a.get('document')}'. Call list_documents."}, "unknown document"
            if not str(a.get("query") or "").strip():
                return {"error": "The 'query' argument is required: pass search keywords as a string."}, "missing query"
            k = max(1, min(int(a.get("top_k") or 4), 8))
            hits = self.store.search(str(a.get("query", "")), k=k, doc_id=doc.doc_id if doc else None)
            for h in hits:
                seen.add((h.chunk.doc_id, h.chunk.page))
            res = [{"document": h.chunk.doc_id, "page": h.chunk.page, "score": round(h.score, 2), "text": h.chunk.text} for h in hits]
            return res or {"result": "No matches. Try other keywords or the other language."}, \
                ", ".join(f"{h.chunk.doc_id} p.{h.chunk.page}" for h in hits) or "no matches"

        if call.name == "read_page":
            doc = self.store.resolve(a.get("document"))
            page = int(a.get("page") or 0)
            if doc is None or not (1 <= page <= len(doc.pages)):
                return {"error": "Unknown document or page out of range."}, "bad page"
            seen.add((doc.doc_id, page))
            return {"document": doc.doc_id, "page": page, "of_pages": len(doc.pages), "text": doc.pages[page - 1].text}, f"{doc.doc_id} p.{page}"

        if call.name == "extract_fields":
            doc = self.store.resolve(a.get("document"))
            if doc is None:
                return {"error": "Unknown document. Call list_documents."}, "unknown document"
            ex = self.store.extraction(doc.doc_id, self.llm)
            for f in ex.fields.values():
                if f.page:
                    seen.add((doc.doc_id, f.page))
            return ex.as_dict(), f"{doc.doc_id}: {sum(1 for f in ex.fields.values() if f.value)} fields"

        return {"error": f"Unknown tool {call.name}"}, "unknown tool"

    # -- citations -----------------------------------------------------------
    def _citations(self, text: str, seen: set[tuple[str, int]]) -> list[Citation]:
        out: list[Citation] = []
        keys: set[tuple[str, int]] = set()
        for m in CITATION_RE.finditer(text):
            doc = self.store.resolve(m.group(1).strip())
            page = int(m.group(2))
            name = doc.doc_id if doc else m.group(1).strip()
            if (name, page) in keys:
                continue
            keys.add((name, page))
            exists = doc is not None and 1 <= page <= len(doc.pages)
            snippet = doc.pages[page - 1].text[:400] if exists else ""
            out.append(Citation(name, page, exists and (name, page) in seen, snippet))
        return out

    # -- main entry ----------------------------------------------------------
    def ask(self, question: str, history: list[tuple[str, str]] | None = None) -> Answer:
        if not self.store.docs:
            return Answer("No documents are loaded yet. Upload a PDF or load the samples first.", mode="none")
        if self.llm is None:
            return self._offline_answer(question)

        seen: set[tuple[str, int]] = set()
        steps: list[Step] = []
        intro = ""
        if history:
            recent = history[-3:]
            intro = "Earlier in this conversation:\n" + "\n".join(f"Q: {q}\nA: {a}" for q, a in recent) + "\n\n"
        docs = ", ".join(self.store.docs)
        messages: list[Any] = [self.llm.user_message(f"{intro}Loaded documents: {docs}\n\nQuestion: {question}")]

        for step in range(self.max_steps):
            last = step == self.max_steps - 1
            turn = self.llm.chat(SYSTEM_PROMPT, messages, TOOLS, allow_tools=not last)
            if turn.raw is not None:
                messages.append(turn.raw)
            if not turn.calls:
                text = turn.text.strip() or "I could not produce an answer."
                return Answer(text, self._citations(text, seen), steps, mode=self.llm.name)
            results = []
            for call in turn.calls:
                result, summary = self._run_tool(call, seen)
                steps.append(Step(call.name, call.args, summary))
                results.append((call, json.loads(json.dumps(result, ensure_ascii=False, default=str))))
            messages.append(self.llm.tool_results(results))
            if last:
                break
        return Answer("I ran out of steps before finishing. Try a narrower question.", [], steps, mode=self.llm.name)

    def _offline_answer(self, question: str) -> Answer:
        """No API key: return the best passages with citations, clearly labelled as search results."""
        hits = self.store.search(question, k=3)
        if not hits:
            return Answer("No matching passages. (Offline mode: keyword search only; add a Gemini key for the agent.)", mode="offline")
        ar = detect_language(question) == "ar"
        head = "نتائج البحث (وضع غير متصل، بدون نموذج لغوي):" if ar else "Top passages (offline mode, no LLM; add a Gemini API key for full answers):"
        parts = [head]
        cites = []
        for h in hits:
            c = h.chunk
            snippet = c.text[:300].replace("\n", " ")
            parts.append(f"- {snippet} … [{c.doc_id} p.{c.page}]")
            cites.append(Citation(c.doc_id, c.page, True, c.text[:400]))
        return Answer("\n".join(parts), cites, [Step("search_documents", {"query": question}, f"{len(hits)} hits")], mode="offline")
