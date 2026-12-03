"""HTML pieces and styling for the Gradio app.

Everything that comes from a document or a model is escaped before it is put
into HTML. `dir="auto"` and `unicode-bidi: plaintext` let each line pick its
own direction, so Arabic and English sit side by side without breaking.
"""

from __future__ import annotations

import html
import json
from typing import Any

import gradio as gr

from .agent import Answer
from .extract import Extraction

FONTS_HEAD = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Noto+Naskh+Arabic:wght@400;600;700&display=swap" rel="stylesheet">
"""

THEME = gr.themes.Base(
    primary_hue=gr.themes.colors.indigo,
    secondary_hue=gr.themes.colors.teal,
    neutral_hue=gr.themes.colors.slate,
    radius_size=gr.themes.sizes.radius_lg,
    font=["Inter", "Noto Naskh Arabic", "ui-sans-serif", "system-ui", "sans-serif"],
    font_mono=["JetBrains Mono", "ui-monospace", "monospace"],
).set(
    body_background_fill="#f6f7fb",
    body_background_fill_dark="#0b1020",
    block_background_fill="#ffffff",
    block_background_fill_dark="#121a2e",
    block_border_color="#e6e8f0",
    block_border_color_dark="#232c45",
    block_shadow="0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.06)",
    button_primary_background_fill="linear-gradient(135deg,#4f46e5,#0d9488)",
    button_primary_background_fill_hover="linear-gradient(135deg,#4338ca,#0f766e)",
    button_primary_text_color="#ffffff",
    input_background_fill="#ffffff",
    input_background_fill_dark="#0f1629",
)

CSS = """
:root { --ink:#0f172a; --muted:#64748b; --line:#e6e8f0; --card:#fff; --soft:#f1f5f9;
        --ok:#059669; --ok-bg:#ecfdf5; --warn:#b45309; --warn-bg:#fffbeb; --brand:#4f46e5; --teal:#0d9488; }
.dark { --ink:#e2e8f0; --muted:#94a3b8; --line:#232c45; --card:#121a2e; --soft:#0f1629;
        --ok:#34d399; --ok-bg:rgba(16,185,129,.12); --warn:#fbbf24; --warn-bg:rgba(245,158,11,.12); }
.gradio-container { max-width: 1280px !important; margin: 0 auto !important; }
footer { display:none !important; }

/* any text block decides its own direction (Arabic RTL, English LTR) */
.bidi p, .bidi li, .bidi td, .bidi blockquote, .message p, .message li, .bidi-text textarea { unicode-bidi: plaintext; text-align: start; }
.message, .bidi-text textarea { font-size: 15px; line-height: 1.65; }
:lang(ar), [dir=rtl] { font-family: 'Noto Naskh Arabic', Inter, sans-serif; }

/* hero */
.hero { position:relative; overflow:hidden; border-radius:20px; padding:30px 34px; color:#fff;
  background: radial-gradient(1200px 300px at 10% -20%, rgba(255,255,255,.18), transparent 60%),
              linear-gradient(135deg,#312e81 0%,#4f46e5 45%,#0d9488 100%); box-shadow: 0 12px 40px rgba(79,70,229,.25); }
.hero, .hero * { color:#fff !important; }
.hero p b { font-weight:700; text-decoration: underline; text-decoration-color: rgba(255,255,255,.35); text-underline-offset: 3px; }
.hero h1 { font-size: 30px; line-height:1.15; font-weight:800; margin:0 0 8px; letter-spacing:-.02em; color:#fff; }
.hero h1 .ar { font-family:'Noto Naskh Arabic',serif; font-weight:700; opacity:.95; }
.hero p { margin:0; max-width: 780px; font-size:15.5px; opacity:.92; color:#fff; }
.hero .chips { display:flex; flex-wrap:wrap; gap:8px; margin-top:16px; }
.hero .chip { background: rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.25); padding:5px 12px;
  border-radius:999px; font-size:12.5px; font-weight:600; backdrop-filter: blur(4px); color:#fff; }
.hero .stats { display:flex; gap:26px; margin-top:20px; flex-wrap:wrap; }
.hero .stat b { display:block; font-size:22px; font-weight:800; }
.hero .stat span { font-size:12px; opacity:.75; text-transform:uppercase; letter-spacing:.06em; }
.hero .gh { position:absolute; top:22px; right:26px; color:#fff; font-size:13px; font-weight:600; text-decoration:none;
  border:1px solid rgba(255,255,255,.35); padding:6px 12px; border-radius:999px; background:rgba(0,0,0,.12); }
@media (max-width: 700px) { .hero { padding:22px 18px; } .hero h1 { font-size:23px; } .hero .gh { position:static; display:inline-block; margin-bottom:10px; } }

/* status pill */
.pill { display:inline-flex; align-items:center; gap:8px; padding:6px 12px; border-radius:999px; font-size:13px; font-weight:600;
  border:1px solid var(--line); background:var(--card); color:var(--ink); }
.pill .dot { width:8px; height:8px; border-radius:50%; }
.pill.on .dot { background:#10b981; box-shadow:0 0 0 4px rgba(16,185,129,.18); }
.pill.off .dot { background:#f59e0b; box-shadow:0 0 0 4px rgba(245,158,11,.18); }
.pill code { font-size:12px; background:var(--soft); padding:1px 6px; border-radius:6px; }

/* section headings */
.sec { font-size:12px; font-weight:700; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); margin:2px 0 8px; }

/* source cards */
.src { border:1px solid var(--line); background:var(--card); border-radius:14px; padding:12px 14px; margin-bottom:10px; }
.src .top { display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:6px; }
.src .doc { font-weight:600; font-size:13px; color:var(--ink); word-break:break-all; }
.badge { font-size:11.5px; font-weight:700; padding:2px 8px; border-radius:999px; white-space:nowrap; }
.badge.page { background:rgba(79,70,229,.1); color:var(--brand); }
.badge.ok { background:var(--ok-bg); color:var(--ok); }
.badge.warn { background:var(--warn-bg); color:var(--warn); }
.badge.type { background:rgba(13,148,136,.12); color:var(--teal); text-transform:capitalize; }
.badge.lang { background:var(--soft); color:var(--muted); text-transform:uppercase; }
.src .snip { font-size:13.5px; color:var(--muted); line-height:1.6; unicode-bidi:plaintext; text-align:start;
  border-inline-start:3px solid var(--line); padding-inline-start:10px; max-height:7.5em; overflow:hidden; }
.empty { border:1.5px dashed var(--line); border-radius:14px; padding:22px; text-align:center; color:var(--muted); font-size:14px; }

/* trace timeline */
.trace { list-style:none; padding:0; margin:0; }
.trace li { position:relative; padding:0 0 12px 22px; font-size:13px; color:var(--ink); }
.trace li:before { content:''; position:absolute; left:5px; top:6px; width:8px; height:8px; border-radius:50%; background:var(--brand); }
.trace li:after { content:''; position:absolute; left:8.5px; top:16px; bottom:0; width:1px; background:var(--line); }
.trace li:last-child:after { display:none; }
.trace code { font-size:12px; background:var(--soft); padding:1px 6px; border-radius:6px; unicode-bidi:plaintext; }
.trace .res { color:var(--muted); display:block; margin-top:2px; }

/* field cards */
.summary { border-radius:14px; padding:14px 16px; margin-bottom:14px; background:linear-gradient(135deg,rgba(79,70,229,.08),rgba(13,148,136,.08));
  border:1px solid var(--line); color:var(--ink); font-size:14.5px; line-height:1.6; }
.summary .meta { display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px; }
.fields { display:grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap:12px; }
.field { border:1px solid var(--line); background:var(--card); border-radius:14px; padding:12px 14px; display:flex; flex-direction:column; gap:6px; }
.field .k { display:flex; justify-content:space-between; align-items:center; gap:8px; font-size:11.5px; font-weight:700;
  letter-spacing:.06em; text-transform:uppercase; color:var(--muted); }
.field .v { font-size:15px; font-weight:600; color:var(--ink); unicode-bidi:plaintext; text-align:start; word-break:break-word; }
.field .v.none { color:var(--muted); font-weight:500; font-style:italic; }
.field .ev { font-size:12.5px; color:var(--muted); unicode-bidi:plaintext; text-align:start; border-inline-start:2px solid var(--line); padding-inline-start:8px; }

/* document library */
.lib { display:grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap:12px; }
.dcard { border:1px solid var(--line); background:var(--card); border-radius:14px; padding:14px; }
.dcard .ic { font-size:22px; }
.dcard .nm { font-weight:600; font-size:13.5px; color:var(--ink); margin:6px 0 8px; word-break:break-all; }
.dcard .row { display:flex; gap:6px; flex-wrap:wrap; }

/* chat + examples */
#chat { border-radius:16px; }
#chat .placeholder { color:var(--muted); }
.examples button, .examples .gallery-item { border-radius:999px !important; font-size:13px !important; }
#ask-row { align-items: stretch; }
#ask-btn { min-width: 110px; }
.tabs > .tab-nav button, button[role=tab] { font-weight:600 !important; font-size:14.5px !important; }
.pill { max-width:100%; flex-wrap:wrap; }
.message, .src .doc, .field .v { overflow-wrap:anywhere; }
.examples button { white-space:normal !important; text-align:start !important; }
@media (max-width: 700px) {
  .tab-container { flex-wrap:wrap !important; min-width:0 !important; }
  button[role=tab] { font-size:13px !important; padding:6px 8px !important; }
  #ask-btn { min-width:0; }
  .hero .chips .chip { font-size:11.5px; }
}
.foot { text-align:center; color:var(--muted); font-size:12.5px; padding:18px 0 6px; }
.foot a { color:inherit; }
"""

TYPE_ICON = {"invoice": "🧾", "contract": "📜", "unknown": "📄"}
LANG_LABEL = {"en": "EN", "ar": "عربي", "mixed": "EN + عربي", "unknown": "?"}


def esc(text: Any) -> str:
    return html.escape("" if text is None else str(text))


def hero(n_docs: int, n_pages: int, repo_url: str) -> str:
    return f"""
<div class="hero">
  <a class="gh" href="{esc(repo_url)}" target="_blank" rel="noopener">★ Source on GitHub</a>
  <h1>Bilingual Document AI Agent <span class="ar" dir="rtl">· وكيل المستندات</span></h1>
  <p>Ask questions about <b>English and Arabic invoices and contracts</b>, pull out key fields, and get answers
  where <b>every claim cites its page</b>, checked against what the agent actually read.</p>
  <div class="chips">
    <span class="chip">🔎 RAG · BM25 + Arabic normalisation</span>
    <span class="chip">🤖 Gemini tool-calling agent</span>
    <span class="chip">📌 Verified page citations</span>
    <span class="chip">🧾 Structured field extraction</span>
    <span class="chip">🌐 English · العربية</span>
  </div>
  <div class="stats">
    <div class="stat"><b>{n_docs}</b><span>sample documents</span></div>
    <div class="stat"><b>{n_pages}</b><span>pages indexed</span></div>
    <div class="stat"><b>$0</b><span>to run · free tier</span></div>
  </div>
</div>"""


def status_pill(active: bool, model: str, source: str) -> str:
    if active:
        return f'<span class="pill on"><span class="dot"></span>Agent online · Gemini <code>{esc(model)}</code> · {esc(source)}</span>'
    return ('<span class="pill off"><span class="dot"></span>Offline mode · keyword search and rule-based extraction. '
            'Add a Gemini key in Settings for the full agent.</span>')


def sources_html(ans: Answer | None) -> str:
    if ans is None:
        return '<div class="empty">Sources appear here, one card per page the answer cites.</div>'
    if not ans.citations:
        return '<div class="empty">This answer has no page citations.</div>'
    cards = []
    for c in ans.citations:
        badge = ('<span class="badge ok">✓ verified</span>' if c.verified
                 else '<span class="badge warn">⚠ not read by agent</span>')
        snippet = esc(c.snippet.replace("\n", " ")[:320])
        cards.append(f"""<div class="src"><div class="top"><span class="doc">{esc(c.document)}</span>
<span class="badge page">p.{c.page}</span>{badge}</div><div class="snip" dir="auto">{snippet}…</div></div>""")
    return "".join(cards)


def trace_html(ans: Answer | None) -> str:
    if ans is None:
        return '<div class="empty">The agent\'s tool calls appear here.</div>'
    if not ans.steps:
        return f'<div class="empty">Answered directly · {esc(ans.mode)}</div>'
    items = []
    for s in ans.steps:
        args = esc(json.dumps(s.args, ensure_ascii=False))
        items.append(f'<li><code>{esc(s.tool)}</code> <code>{args}</code><span class="res">→ {esc(s.summary)}</span></li>')
    return f'<div class="sec">{len(ans.steps)} tool call(s) · {esc(ans.mode)}</div><ul class="trace">{"".join(items)}</ul>'


def fields_html(ex: Extraction | None, note: str = "") -> str:
    if ex is None:
        return '<div class="empty">Pick a document and press <b>Extract fields</b>.</div>'
    meta = (f'<span class="badge type">{esc(ex.doc_type)}</span>'
            f'<span class="badge lang">{esc(LANG_LABEL.get(ex.language, ex.language))}</span>'
            f'<span class="badge page">{esc(ex.mode)}</span>')
    summary = f'<div dir="auto">{esc(ex.summary_en)}</div>' if ex.summary_en else ""
    note_html = f'<div style="margin-top:6px;color:var(--warn)">{esc(note)}</div>' if note else ""
    cards = []
    for k, v in ex.fields.items():
        label = k.replace("_", " ")
        page = f'<span class="badge page">p.{v.page}</span>' if v.page else ""
        val = f'<div class="v" dir="auto">{esc(v.value)}</div>' if v.value else '<div class="v none">not found</div>'
        ev = f'<div class="ev" dir="auto">“{esc(v.evidence[:140])}”</div>' if v.evidence else ""
        cards.append(f'<div class="field"><div class="k"><span>{esc(label)}</span>{page}</div>{val}{ev}</div>')
    return f'<div class="summary"><div class="meta">{meta}</div>{summary}{note_html}</div><div class="fields">{"".join(cards)}</div>'


def library_html(listing: list[dict]) -> str:
    if not listing:
        return '<div class="empty">No documents loaded.</div>'
    cards = []
    for d in listing:
        ocr = f'<span class="badge warn">{d["ocr_pages"]} OCR</span>' if d.get("ocr_pages") else ""
        cards.append(f"""<div class="dcard"><div class="ic">{TYPE_ICON.get(d['type'], '📄')}</div>
<div class="nm">{esc(d['document'])}</div><div class="row"><span class="badge type">{esc(d['type'])}</span>
<span class="badge lang">{esc(LANG_LABEL.get(d['language'], d['language']))}</span>
<span class="badge page">{d['pages']} page{'s' if d['pages'] != 1 else ''}</span>{ocr}</div></div>""")
    return f'<div class="lib">{"".join(cards)}</div>'


def footer(repo_url: str) -> str:
    return (f'<div class="foot">Built by Sanjeev Hanchinal · <a href="{esc(repo_url)}" target="_blank" rel="noopener">GitHub</a> · '
            'All sample documents are synthetic. Please don\'t upload confidential files.</div>')
