"""Gradio UI. Entry point for any host: `python app.py` (listens on $PORT, default 7860)."""

from __future__ import annotations

import copy
import io
import json
import os
import tempfile

import gradio as gr
from PIL import Image

from docagent import ui
from docagent.agent import Answer, DocAgent
from docagent.ingest import render_page_png
from docagent.llm import DEFAULT_MODEL, GeminiLLM, LLMError
from docagent.gemini_guard import Guard, client_ip
from docagent.store import DocumentStore

REPO_URL = "https://github.com/sanjeevH-1/docagent-ar-en"
MODELS = [DEFAULT_MODEL, "gemini-3.5-flash", "gemini-3.8-flash", "gemini-2.5-flash"]
MODELS = list(dict.fromkeys(MODELS))

# Samples are parsed once at start-up; each browser session gets its own copy,
# so one visitor's uploads are never visible to another.
SAMPLE_STORE = DocumentStore()
SAMPLE_STORE.add_samples()
N_PAGES = sum(len(d.pages) for d in SAMPLE_STORE.docs.values())

EXAMPLES = [
    "What is the total amount due on the Arabic invoice, and when is it due?",
    "Compare the termination notice periods in the two contracts.",
    "ما هي مدة عقد الصيانة وكم قيمته؟",
    "Which invoices charge VAT, and at what rate?",
    "What happens if the Saudi invoice is paid late?",
    "Who signed the master services agreement, and when?",
]

CHAT_PLACEHOLDER = """
### Ask anything about the documents
English or Arabic, one document or several. Every answer cites its pages, e.g. `[contract.pdf p.3]`.
"""


def new_store() -> DocumentStore:
    return copy.deepcopy(SAMPLE_STORE)


# Shared limits for the server's free Gemini key (one quota file for every demo on the VM).
# A visitor who pastes their own key is not limited by them.
GUARD = Guard.from_env("docs", daily_cap=250, ip_per_hour=15, ip_per_day=40)


def uses_demo_key(key: str) -> bool:
    return not (key or "").strip() and bool(os.environ.get("GEMINI_API_KEY"))


def visitor_ok(request: gr.Request | None, key: str) -> tuple[bool, str]:
    """One visitor action that may spend the demo key: count it per IP, or refuse with a friendly message."""
    if not uses_demo_key(key):
        return True, ""
    ip = client_ip(request.headers.get("x-forwarded-for") if request else None,
                   request.client.host if request and request.client else None)
    return GUARD.visitor(ip)


def get_llm(key: str, model: str):
    own = (key or "").strip()
    key = own or os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None
    return GeminiLLM(api_key=key, model=(model or "").strip() or DEFAULT_MODEL, guard=None if own else GUARD)


def status(key: str, model: str) -> str:
    if (key or "").strip():
        return ui.status_pill(True, model or DEFAULT_MODEL, "your key, this session only")
    if os.environ.get("GEMINI_API_KEY"):
        return ui.status_pill(True, model or DEFAULT_MODEL, "demo key")
    return ui.status_pill(False, "", "")


def page_image(store: DocumentStore, doc_id: str, page: int) -> Image.Image | None:
    doc = store.docs.get(doc_id)
    if not doc or not (1 <= page <= len(doc.pages)):
        return None
    return Image.open(io.BytesIO(render_page_png(doc.path, page, zoom=1.6)))


# ---------------------------------------------------------------------------
# Ask
# ---------------------------------------------------------------------------
def ask(question: str, chat: list, store: DocumentStore, key: str, model: str, request: gr.Request = None):
    question = (question or "").strip()
    chat = chat or []
    if not question:
        yield chat, "", gr.skip(), gr.skip(), gr.skip()
        return
    ok, busy = visitor_ok(request, key)
    if not ok:
        yield chat + [{"role": "user", "content": question}, {"role": "assistant", "content": f"⏳ {busy}"}], "", gr.skip(), gr.skip(), gr.skip()
        return
    # show the question at once, with a thinking bubble
    pending = chat + [{"role": "user", "content": question},
                      {"role": "assistant", "content": "_Searching the documents…_"}]
    yield pending, "", gr.skip(), gr.skip(), gr.skip()

    history = []
    for i in range(0, len(chat) - 1, 2):
        if chat[i]["role"] == "user" and chat[i + 1]["role"] == "assistant":
            history.append((str(chat[i]["content"]), str(chat[i + 1]["content"])))
    try:
        ans = DocAgent(store, get_llm(key, model)).ask(question, history)
    except LLMError as e:
        ans = Answer(f"⚠️ {e}", mode="error")
    gallery = [(page_image(store, c.document, c.page), f"{c.document} · p.{c.page}")
               for c in ans.citations if c.document in store.docs][:4]
    final = chat + [{"role": "user", "content": question}, {"role": "assistant", "content": ans.text}]
    yield final, "", ui.sources_html(ans), gallery, ui.trace_html(ans)


def clear_chat():
    return [], ui.sources_html(None), [], ui.trace_html(None)


# ---------------------------------------------------------------------------
# Extract
# ---------------------------------------------------------------------------
def run_extract(store: DocumentStore, doc_id: str, key: str, model: str, request: gr.Request = None):
    if doc_id not in store.docs:
        return ui.fields_html(None), None, None
    note = ""
    ok, busy = visitor_ok(request, key)
    try:
        if not ok:
            raise LLMError(busy)
        ex = store.extraction(doc_id, get_llm(key, model))
    except LLMError as e:
        ex = store.extraction(doc_id, None)
        note = f"{e} Showing rule-based extraction instead."
    out = os.path.join(tempfile.gettempdir(), f"{os.path.splitext(doc_id)[0]}.fields.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(ex.as_dict(), fh, ensure_ascii=False, indent=2)
    return ui.fields_html(ex, note), out, page_image(store, doc_id, 1)


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------
def doc_choices(store: DocumentStore):
    names = list(store.docs)
    return gr.update(choices=names, value=names[0] if names else None)


def upload(files, store: DocumentStore, key: str, model: str, request: gr.Request = None):
    msgs = []
    try:
        ok, busy = visitor_ok(request, key) if files else (True, "")
        if not ok:
            raise LLMError(f"{busy} Files are read without the AI for now, so scanned pages stay empty.")
        llm = get_llm(key, model)
    except LLMError as e:
        llm, msgs = None, [f"⏳ {e}"]
    for f in files or []:
        path = f if isinstance(f, str) else f.name
        try:
            doc = store.add(path, llm=llm)
            empty = sum(1 for p in doc.pages if not p.text)
            note = f" · {empty} page(s) without text (add a Gemini key to read scans)" if empty else ""
            msgs.append(f"✅ **{doc.doc_id}**: {len(doc.pages)} page(s){note}")
        except Exception as e:  # show the reason instead of a generic error
            msgs.append(f"❌ **{os.path.basename(path)}**: {e}")
    dd = doc_choices(store)
    return store, "\n\n".join(msgs) or "No files.", ui.library_html(store.listing()), dd, dd


def reset(store: DocumentStore):
    store = new_store()
    dd = doc_choices(store)
    return store, "Reset to the sample documents.", ui.library_html(store.listing()), dd, dd


def view_page(store: DocumentStore, doc_id: str, page: float):
    doc = store.docs.get(doc_id)
    if not doc:
        return None, "", gr.update()
    page = max(1, min(int(page or 1), len(doc.pages)))
    return page_image(store, doc_id, page), doc.pages[page - 1].text, gr.update(maximum=len(doc.pages))


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
first_doc = next(iter(SAMPLE_STORE.docs))

with gr.Blocks(title="Bilingual Document AI Agent", delete_cache=(1800, 3600)) as demo:
    store = gr.State(new_store)

    gr.HTML(ui.hero(len(SAMPLE_STORE.docs), N_PAGES, REPO_URL))
    with gr.Row(equal_height=True):
        pill = gr.HTML(status("", DEFAULT_MODEL))
    with gr.Accordion("Settings · use your own Gemini key (optional)", open=False):
        with gr.Row():
            api_key = gr.Textbox(label="Gemini API key", type="password", scale=3,
                                 placeholder="Paste a free key from aistudio.google.com/apikey. It's kept in this browser session only.")
            model = gr.Dropdown(MODELS, value=DEFAULT_MODEL, label="Model", allow_custom_value=True, scale=1)
    for comp in (api_key, model):
        comp.change(status, [api_key, model], pill)

    with gr.Tabs():
        # ---------------- Ask ----------------
        with gr.Tab("Ask the documents"):
            with gr.Row(equal_height=False):
                with gr.Column(scale=7):
                    chatbot = gr.Chatbot(elem_id="chat", height=520, show_label=False, placeholder=CHAT_PLACEHOLDER,
                                         buttons=["copy"], elem_classes=["bidi"])
                    with gr.Row(elem_id="ask-row"):
                        q = gr.Textbox(placeholder="Ask in English or Arabic…  اسأل بالعربية أو الإنجليزية", show_label=False,
                                       scale=6, lines=1, max_lines=4, elem_classes=["bidi-text"], autofocus=True)
                        send = gr.Button("Ask", variant="primary", scale=1, elem_id="ask-btn")
                    gr.Examples(EXAMPLES, inputs=q, label="Try one of these", examples_per_page=6, elem_id="examples")
                    clear = gr.Button("New conversation", size="sm", variant="secondary")
                with gr.Column(scale=5):
                    gr.HTML('<div class="sec">Sources</div>')
                    sources = gr.HTML(ui.sources_html(None))
                    gr.HTML('<div class="sec">Cited pages</div>')
                    cited = gr.Gallery(label="Cited pages", columns=2, height=260, object_fit="contain", show_label=False, elem_id="cited")
                    with gr.Accordion("How the agent worked", open=False):
                        trace = gr.HTML(ui.trace_html(None))
            outs = [chatbot, q, sources, cited, trace]
            send.click(ask, [q, chatbot, store, api_key, model], outs)
            q.submit(ask, [q, chatbot, store, api_key, model], outs)
            clear.click(clear_chat, None, [chatbot, sources, cited, trace])

        # ---------------- Extract ----------------
        with gr.Tab("Extract fields"):
            with gr.Row(equal_height=True):
                ex_doc = gr.Dropdown(list(SAMPLE_STORE.docs), value=first_doc, label="Document", scale=4)
                ex_btn = gr.Button("Extract fields", variant="primary", scale=1)
            with gr.Row(equal_height=False):
                with gr.Column(scale=8):
                    ex_out = gr.HTML(ui.fields_html(None))
                with gr.Column(scale=4):
                    ex_img = gr.Image(label="Page 1", height=420, interactive=False)
                    ex_file = gr.File(label="Download fields as JSON")
            ex_btn.click(run_extract, [store, ex_doc, api_key, model], [ex_out, ex_file, ex_img])

        # ---------------- Documents ----------------
        with gr.Tab("Documents"):
            with gr.Row(equal_height=False):
                with gr.Column(scale=5):
                    files = gr.File(label="Upload PDFs or page images (EN / AR)", file_count="multiple", height=170,
                                    file_types=[".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"])
                    up_status = gr.Markdown()
                    reset_btn = gr.Button("Reset to sample documents", size="sm", variant="secondary")
                with gr.Column(scale=7):
                    gr.HTML('<div class="sec">Library</div>')
                    library = gr.HTML(ui.library_html(SAMPLE_STORE.listing()))
            gr.HTML('<div class="sec" style="margin-top:12px">Page viewer</div>')
            with gr.Row():
                pv_doc = gr.Dropdown(list(SAMPLE_STORE.docs), value=first_doc, label="Document", scale=4)
                pv_page = gr.Number(label="Page", value=1, precision=0, minimum=1, scale=1)
            with gr.Row(equal_height=False):
                pv_img = gr.Image(label="Page image", height=560, interactive=False)
                pv_text = gr.Textbox(label="Extracted text (what the agent searches)", lines=24, max_lines=24,
                                     elem_classes=["bidi-text"])
            files.upload(upload, [files, store, api_key, model], [store, up_status, library, ex_doc, pv_doc])
            reset_btn.click(reset, [store], [store, up_status, library, ex_doc, pv_doc])
            for ev in (pv_doc.change, pv_page.change):
                ev(view_page, [store, pv_doc, pv_page], [pv_img, pv_text, pv_page])
            demo.load(view_page, [store, pv_doc, pv_page], [pv_img, pv_text, pv_page])

    gr.HTML(ui.footer(REPO_URL))

if __name__ == "__main__":
    demo.launch(server_name=os.environ.get("HOST", "0.0.0.0"), server_port=int(os.environ.get("PORT", 7860)),
                theme=ui.THEME, css=ui.CSS, head=ui.FONTS_HEAD, show_error=True, max_file_size="25mb")
