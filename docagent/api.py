"""REST API with FastAPI: the same agent for other programs to call.

Run:  uvicorn docagent.api:app --reload    then open http://localhost:8000/docs

This keeps one shared store per process, which suits a single-user or internal
service. The public demo uses the Gradio app, where each visitor gets their own store.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from pydantic import BaseModel

from .agent import DocAgent
from .llm import GeminiLLM, LLMError
from .store import SUPPORTED, DocumentStore

app = FastAPI(title="Bilingual Document AI Agent", version="0.1.0",
              description="Extract fields from English/Arabic invoices and contracts and answer questions with page citations.")
store = DocumentStore()
store.add_samples()
UPLOAD_DIR = Path(tempfile.mkdtemp(prefix="docagent_"))


def _llm():
    try:
        return GeminiLLM()
    except LLMError:
        return None  # offline mode


class AskRequest(BaseModel):
    question: str
    history: list[tuple[str, str]] = []


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "documents": len(store.docs), "llm": _llm() is not None}


@app.get("/documents")
def list_documents() -> list[dict]:
    return store.listing()


@app.post("/documents")
async def upload(file: UploadFile) -> dict:
    name = Path(file.filename or "upload.pdf").name
    if Path(name).suffix.lower() not in SUPPORTED:
        raise HTTPException(400, f"Unsupported file type. Use one of {sorted(SUPPORTED)}")
    dest = UPLOAD_DIR / name
    with dest.open("wb") as fh:
        shutil.copyfileobj(file.file, fh)
    doc = store.add(dest, llm=_llm())
    return {"document": doc.doc_id, "pages": len(doc.pages), "language": doc.lang}


@app.delete("/documents/{doc_id}")
def delete(doc_id: str) -> dict:
    if doc_id not in store.docs:
        raise HTTPException(404, "Unknown document")
    store.remove(doc_id)
    return {"deleted": doc_id}


@app.get("/documents/{doc_id}/fields")
def fields(doc_id: str) -> dict:
    if doc_id not in store.docs:
        raise HTTPException(404, "Unknown document")
    try:
        return store.extraction(doc_id, _llm()).as_dict()
    except LLMError as e:
        raise HTTPException(503, str(e)) from e


@app.post("/ask")
def ask(req: AskRequest) -> dict:
    try:
        ans = DocAgent(store, _llm()).ask(req.question, req.history)
    except LLMError as e:
        raise HTTPException(503, str(e)) from e
    return {
        "answer": ans.text,
        "mode": ans.mode,
        "all_citations_verified": ans.all_verified,
        "citations": [vars(c) for c in ans.citations],
        "steps": [vars(s) for s in ans.steps],
    }
