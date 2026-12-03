"""Gradio UI. This is the Hugging Face Spaces entry point: `python app.py`."""

from __future__ import annotations

import copy
import io
import json
import os
import tempfile

import gradio as gr
from PIL import Image

from docagent.agent import Answer, DocAgent
from docagent.ingest import render_page_png
from docagent.llm import DEFAULT_MODEL, GeminiLLM, LLMError
from docagent.store import DocumentStore

# Samples are parsed once at start-up; each browser session gets its own copy,
# so one visitor's uploads are never visible to another.
SAMPLE_STORE = DocumentStore()
SAMPLE_STORE.add_samples()

EXAMPLES = [
    "What is the total amount due on the Arabic invoice, and when is it due?",
    "Compare the termination notice periods in the two contracts.",
    "Which invoices charge VAT, and at what rate?",
    "ما هي مدة عقد الصيانة وكم قيمته؟",
    "What happens if the Saudi invoice is paid late?",
    "Who signed the master services agreement?",
]

INTRO = """
# 📄 Bilingual Document AI Agent: English & Arabic invoices and contracts
Upload PDFs (or use the built-in **synthetic** samples), pull out key fields, and ask questions.
Every answer cites the page it came from, and each citation is checked against the pages the agent actually read.

* **With a Gemini API key** (free from [Google AI Studio](https://aistudio.google.com/apikey)): full agent with tool use, LLM extraction, and transcription of scanned pages.
* **Without a key**: offline mode with Arabic-aware keyword search and rule-based extraction.

The sample documents are made up. Please don't upload confidential documents to a public demo.
"""


def new_store() -> DocumentStore:
    return copy.deepcopy(SAMPLE_STORE)


def get_llm(key: str, model: str):
    key = (key or "").strip() or os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None
    return GeminiLLM(api_key=key, model=(model or "").strip() or DEFAULT_MODEL)


def mode_line(key: str, model: str) -> str:
    if (key or "").strip():
        return f"🟢 Agent mode: Gemini `{model or DEFAULT_MODEL}` (your key, used only for this session)"
    if os.environ.get("GEMINI_API_KEY"):
        return f"🟢 Agent mode: Gemini `{model or DEFAULT_MODEL}` (Space key)"
    return "🟡 Offline mode: keyword search and rule-based extraction. Add a Gemini key for the full agent."


def page_image(store: DocumentStore, doc_id: str, page: int) -> Image.Image | None:
    doc = store.docs.get(doc_id)
    if not doc or not (1 <= page <= len(doc.pages)):
        return None
    return Image.open(io.BytesIO(render_page_png(doc.path, page, zoom=1.5)))


# ---------------------------------------------------------------------------
# Documents tab
# ---------------------------------------------------------------------------
def doc_table(store: DocumentStore) -> list[list]:
    return [[d["document"], d["type"], d["language"], d["pages"], d["ocr_pages"]] for d in store.listing()]


def refresh(store: DocumentStore):
    names = list(store.docs)
    first = names[0] if names else None
    dd = gr.update(choices=names, value=first)
    return doc_table(store), dd, dd


def upload(files, store: DocumentStore, key: str, model: str):
    msgs = []
    try:
        llm = get_llm(key, model)
    except LLMError as e:
        llm, msgs = None, [f"⚠️ {e}"]
    for f in files or []:
        path = f if isinstance(f, str) else f.name
        try:
            doc = store.add(path, llm=llm)
            empty = sum(1 for p in doc.pages if not p.text)
            note = f" ({empty} page(s) have no text: add a Gemini key to transcribe scanned pages)" if empty else ""
            msgs.append(f"✅ {doc.doc_id}: {len(doc.pages)} page(s), language: {doc.lang}{note}")
        except Exception as e:  # show the reason instead of a generic error
            msgs.append(f"❌ {os.path.basename(path)}: {e}")
    return (store, "\n\n".join(msgs) or "No files.", *refresh(store))


def reset(store: DocumentStore):
    store = new_store()
    return (store, "Reset to the 5 sample documents.", *refresh(store))


def view_page(store: DocumentStore, doc_id: str, page: float):
    page = int(page or 1)
    doc = store.docs.get(doc_id)
    if not doc:
        return None, ""
    page = max(1, min(page, len(doc.pages)))
    return page_image(store, doc_id, page), doc.pages[page - 1].text


# ---------------------------------------------------------------------------
# Extract tab
# ---------------------------------------------------------------------------
def run_extract(store: DocumentStore, doc_id: str, key: str, model: str):
    if doc_id not in store.docs:
        return [], "Pick a document.", None
    try:
        ex = store.extraction(doc_id, get_llm(key, model))
    except LLMError as e:
        ex = store.extraction(doc_id, None)
        warn = f"⚠️ {e} Falling back to rule-based extraction.\n\n"
    else:
        warn = ""
    head = f"{warn}**Type:** {ex.doc_type} · **Language:** {ex.language} · **Mode:** {ex.mode}"
    if ex.summary_en:
        head += f"\n\n**Summary:** {ex.summary_en}"
    out = os.path.join(tempfile.gettempdir(), f"{os.path.splitext(doc_id)[0]}.fields.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(ex.as_dict(), fh, ensure_ascii=False, indent=2)
    return ex.as_rows(), head, out


# ---------------------------------------------------------------------------
# Ask tab
# ---------------------------------------------------------------------------
def format_sources(ans: Answer) -> str:
    if not ans.citations:
        return "_No citations in this answer._"
    lines = []
    for c in ans.citations:
        mark = "✅ verified" if c.verified else "⚠️ not among the pages the agent read"
        snippet = c.snippet.replace("\n", " ")[:220]
        lines.append(f"**{c.document} · page {c.page}** ({mark})\n> {snippet}…")
    return "\n\n".join(lines)


def format_trace(ans: Answer) -> str:
    if not ans.steps:
        return f"_Mode: {ans.mode}. No tool calls._"
    rows = [f"{i}. `{s.tool}({json.dumps(s.args, ensure_ascii=False)})` → {s.summary}" for i, s in enumerate(ans.steps, 1)]
    return f"_Mode: {ans.mode}_\n\n" + "\n".join(rows)


def ask(question: str, chat: list, store: DocumentStore, key: str, model: str):
    question = (question or "").strip()
    if not question:
        return chat, "", "", [], ""
    history = []
    msgs = chat or []
    for i in range(0, len(msgs) - 1, 2):
        if msgs[i]["role"] == "user" and msgs[i + 1]["role"] == "assistant":
            history.append((str(msgs[i]["content"]), str(msgs[i + 1]["content"])))
    try:
        ans = DocAgent(store, get_llm(key, model)).ask(question, history)
    except LLMError as e:
        ans = Answer(f"⚠️ {e}", mode="error")
    gallery = [(page_image(store, c.document, c.page), f"{c.document} p.{c.page}") for c in ans.citations if c.document in store.docs][:4]
    chat = msgs + [{"role": "user", "content": question}, {"role": "assistant", "content": ans.text}]
    return chat, "", format_sources(ans), gallery, format_trace(ans)


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
with gr.Blocks(title="Bilingual Document AI Agent") as demo:
    store = gr.State(new_store)
    gr.Markdown(INTRO)
    with gr.Accordion("⚙️ Gemini settings", open=False):
        with gr.Row():
            api_key = gr.Textbox(label="Gemini API key (optional, kept only in this browser session)", type="password", scale=3)
            model = gr.Textbox(label="Model", value=DEFAULT_MODEL, scale=1)
    mode = gr.Markdown(mode_line("", DEFAULT_MODEL))
    api_key.change(mode_line, [api_key, model], mode)
    model.change(mode_line, [api_key, model], mode)

    with gr.Tab("💬 Ask"):
        with gr.Row():
            with gr.Column(scale=3):
                chatbot = gr.Chatbot(height=430, label="Conversation", buttons=["copy"])
                with gr.Row():
                    q = gr.Textbox(placeholder="Ask in English or Arabic…", show_label=False, scale=5)
                    send = gr.Button("Ask", variant="primary", scale=1)
                gr.Examples(EXAMPLES, inputs=q)
                clear = gr.Button("Clear conversation", size="sm")
            with gr.Column(scale=2):
                gr.Markdown("### Sources")
                sources = gr.Markdown()
                cited = gr.Gallery(label="Cited pages", columns=2, height=300)
                with gr.Accordion("Agent trace", open=False):
                    trace = gr.Markdown()
        send.click(ask, [q, chatbot, store, api_key, model], [chatbot, q, sources, cited, trace])
        q.submit(ask, [q, chatbot, store, api_key, model], [chatbot, q, sources, cited, trace])
        clear.click(lambda: ([], "", [], ""), None, [chatbot, sources, cited, trace])

    with gr.Tab("🧾 Extract fields"):
        with gr.Row():
            ex_doc = gr.Dropdown(label="Document", choices=list(SAMPLE_STORE.docs), value=next(iter(SAMPLE_STORE.docs)))
            ex_btn = gr.Button("Extract", variant="primary")
        ex_head = gr.Markdown()
        ex_table = gr.Dataframe(headers=["field", "value", "page", "evidence"], wrap=True, interactive=False)
        ex_file = gr.File(label="Download JSON")
        ex_btn.click(run_extract, [store, ex_doc, api_key, model], [ex_table, ex_head, ex_file])

    with gr.Tab("📂 Documents"):
        with gr.Row():
            files = gr.File(label="Upload PDFs or page images", file_count="multiple",
                            file_types=[".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"])
            with gr.Column():
                status = gr.Markdown()
                reset_btn = gr.Button("Reset to sample documents")
        table = gr.Dataframe(headers=["document", "type", "language", "pages", "ocr pages"],
                             value=doc_table(SAMPLE_STORE), interactive=False)
        with gr.Row():
            pv_doc = gr.Dropdown(label="Preview document", choices=list(SAMPLE_STORE.docs), value=next(iter(SAMPLE_STORE.docs)))
            pv_page = gr.Number(label="Page", value=1, precision=0, minimum=1)
        with gr.Row():
            pv_img = gr.Image(label="Page", height=520)
            pv_text = gr.Textbox(label="Extracted text", lines=22)
        files.upload(upload, [files, store, api_key, model], [store, status, table, ex_doc, pv_doc])
        reset_btn.click(reset, [store], [store, status, table, ex_doc, pv_doc])
        for ev in (pv_doc.change, pv_page.change):
            ev(view_page, [store, pv_doc, pv_page], [pv_img, pv_text])

if __name__ == "__main__":
    demo.launch(server_name=os.environ.get("HOST", "0.0.0.0"), server_port=int(os.environ.get("PORT", 7860)))
