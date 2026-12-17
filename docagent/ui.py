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
<meta name="color-scheme" content="dark">
<script>
// Always dark, whatever the phone or computer is set to
(function () {
  function dark() { if (document.body && !document.body.classList.contains("dark")) document.body.classList.add("dark"); }
  document.addEventListener("DOMContentLoaded", function () {
    dark(); new MutationObserver(dark).observe(document.body, { attributes: true, attributeFilter: ["class"] });
  });
})();
</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@300..700&family=Geist+Mono:wght@400;500&family=Instrument+Serif:ital@0;1&family=Noto+Naskh+Arabic:wght@400;600;700&display=swap" rel="stylesheet">
"""

THEME = gr.themes.Base(
    primary_hue=gr.themes.colors.indigo,
    secondary_hue=gr.themes.colors.teal,
    neutral_hue=gr.themes.colors.slate,
    radius_size=gr.themes.sizes.radius_lg,
    font=["Geist", "Noto Naskh Arabic", "ui-sans-serif", "system-ui", "sans-serif"],
    font_mono=["Geist Mono", "ui-monospace", "monospace"],
).set(
    body_background_fill="#0A0907", body_background_fill_dark="#0A0907",
    body_text_color="#EDE8DF", body_text_color_dark="#EDE8DF",
    body_text_color_subdued="#9A9287", body_text_color_subdued_dark="#9A9287",
    background_fill_primary="#12100D", background_fill_primary_dark="#12100D",
    background_fill_secondary="#171410", background_fill_secondary_dark="#171410",
    block_background_fill="rgba(255,255,255,.03)", block_background_fill_dark="rgba(255,255,255,.03)",
    block_border_color="rgba(255,255,255,.08)", block_border_color_dark="rgba(255,255,255,.08)",
    block_label_text_color="#9A9287", block_label_text_color_dark="#9A9287",
    block_label_background_fill="transparent", block_label_background_fill_dark="transparent",
    block_title_text_color="#EDE8DF", block_title_text_color_dark="#EDE8DF",
    border_color_primary="rgba(255,255,255,.1)", border_color_primary_dark="rgba(255,255,255,.1)",
    block_shadow="none", block_shadow_dark="none",
    button_primary_background_fill="linear-gradient(180deg,#FFD66B,#F5B83D)", button_primary_background_fill_dark="linear-gradient(180deg,#FFD66B,#F5B83D)",
    button_primary_background_fill_hover="linear-gradient(180deg,#FFE08A,#F7C351)", button_primary_background_fill_hover_dark="linear-gradient(180deg,#FFE08A,#F7C351)",
    button_primary_text_color="#1A1205", button_primary_text_color_dark="#1A1205",
    button_secondary_background_fill="rgba(255,255,255,.05)", button_secondary_background_fill_dark="rgba(255,255,255,.05)",
    button_secondary_text_color="#EDE8DF", button_secondary_text_color_dark="#EDE8DF",
    input_background_fill="rgba(0,0,0,.35)", input_background_fill_dark="rgba(0,0,0,.35)",
    input_border_color="rgba(255,255,255,.1)", input_border_color_dark="rgba(255,255,255,.1)",
    color_accent="#F5B83D", color_accent_soft="rgba(245,184,61,.12)", color_accent_soft_dark="rgba(245,184,61,.12)",
    link_text_color="#F5C451", link_text_color_dark="#F5C451",
)

CSS = """
:root { color-scheme: dark; }
:root, .dark { --ink:#EDE8DF; --muted:#9A9287; --line:rgba(255,255,255,.08); --card:rgba(255,255,255,.03); --soft:rgba(255,255,255,.05);
        --ok:#5BE3A6; --ok-bg:rgba(91,227,166,.12); --warn:#F5B83D; --warn-bg:rgba(245,184,61,.12); --brand:#F5C451; --teal:#7CC9C0; --hl:rgba(245,196,81,.28); }
.dark { --ink:#e2e8f0; --muted:#94a3b8; --line:#232c45; --card:#121a2e; --soft:#0f1629;
        --ok:#34d399; --ok-bg:rgba(16,185,129,.12); --warn:#fbbf24; --warn-bg:rgba(245,158,11,.12); }
.gradio-container { max-width: 1280px !important; margin: 0 auto !important; }
footer { display:none !important; }

/* any text block decides its own direction (Arabic RTL, English LTR) */
.bidi p, .bidi li, .bidi td, .bidi blockquote, .message p, .message li, .bidi-text textarea { unicode-bidi: plaintext; text-align: start; }
.message, .bidi-text textarea { font-size: 15px; line-height: 1.65; }
:lang(ar), [dir=rtl] { font-family: 'Noto Naskh Arabic', Inter, sans-serif; }

/* hero: words on the left, a page being read on the right */
body, gradio-app { background: radial-gradient(900px 520px at 85% -10%, rgba(245,184,61,.10), transparent 60%), #0A0907 !important; }
.hero { position:relative; margin-top:30px; display:grid; grid-template-columns: minmax(0,1.25fr) minmax(0,.75fr); gap:36px; align-items:center;
  padding:34px 6px 18px; animation: up .9s cubic-bezier(.2,.7,.1,1) both; }
@keyframes up { from { opacity:0; transform:translateY(14px); filter:blur(6px); } }
.hero .kick { font:500 12px 'Geist Mono',monospace; letter-spacing:.12em; text-transform:uppercase; color:#F5C451; margin:0 0 14px; }
.hero h1 { font: 400 54px/1.02 'Instrument Serif', Georgia, serif; letter-spacing:-.02em; margin:0 0 14px; color:#F6F1E8; }
.hero h1 em { font-style:italic; color:#F5C451; }
.hero h1 .ar { font-family:'Noto Naskh Arabic',serif; font-size:.5em; color:#9A9287; display:block; margin-top:10px; text-align:left; }
.hero p { margin:0; max-width:600px; font-size:16px; line-height:1.6; color:#B8B0A4; }
.hero .chips { display:flex; flex-wrap:wrap; gap:6px 18px; margin-top:20px; }
.hero .chip { font:500 12.5px 'Geist Mono',monospace; color:#9A9287; display:inline-flex; align-items:center; gap:8px; }
.hero .chip::before { content:''; width:5px; height:5px; border-radius:50%; background:#F5C451; box-shadow:0 0 8px #F5C451; }
.hero .stats { display:flex; gap:34px; margin-top:24px; flex-wrap:wrap; }
.hero .stat b { display:block; font:400 34px/1 'Instrument Serif',serif; color:#F6F1E8; }
.hero .stat span { font:500 11px 'Geist Mono',monospace; color:#7D766B; text-transform:uppercase; letter-spacing:.1em; }
.hero .gh { position:absolute; top:-14px; left:6px; color:#B8B0A4; font-size:13px; text-decoration:none;
  border:1px solid rgba(255,255,255,.12); padding:7px 14px; border-radius:999px; transition: border-color .2s, color .2s; }
.hero .gh:hover { border-color:#F5C451; color:#F5C451; }
/* the page being read */
.sheet { position:relative; aspect-ratio: 3/3.6; border-radius:14px; padding:24px 22px; overflow:hidden; transform: rotate(-2.5deg);
  background: linear-gradient(180deg,#F7F2E8,#ECE4D4); box-shadow: 0 50px 100px -30px rgba(0,0,0,.9), 0 0 0 1px rgba(255,255,255,.1), 0 0 80px -20px rgba(245,184,61,.35);
  animation: up 1.1s .15s cubic-bezier(.2,.7,.1,1) both; }
.sheet .hd { display:flex; justify-content:space-between; font:600 11px 'Geist Mono',monospace; color:#3B342A; margin-bottom:16px; }
.sheet .ln { height:7px; border-radius:4px; background:#D3C9B6; margin:9px 0; position:relative; }
.sheet .ln.hl::after { content:''; position:absolute; inset:-4px -5px; border-radius:4px; background:var(--hl); transform-origin:left; transform:scaleX(0);
  animation: mark 6s infinite; }
.sheet .ln.hl.b::after { animation-delay: 1.4s; } .sheet .ln.hl.c::after { animation-delay: 2.8s; }
@keyframes mark { 0%,8% { transform:scaleX(0); } 18%,80% { transform:scaleX(1); } 92%,100% { transform:scaleX(1); opacity:0; } }
.sheet .ar-ln { direction:rtl; font:600 13px 'Noto Naskh Arabic',serif; color:#5A5145; margin:12px 0 6px; }
.sheet .tot { display:flex; justify-content:space-between; margin-top:16px; padding-top:10px; border-top:1px dashed #BDB19C; font:600 12px 'Geist Mono',monospace; color:#2A241C; }
.sheet .scan { position:absolute; left:0; right:0; height:70px; mix-blend-mode:multiply; top:-70px; pointer-events:none;
  background: linear-gradient(180deg, transparent, rgba(245,184,61,.25) 85%, rgba(255,214,107,.9) 100%); animation: scan 3.2s cubic-bezier(.45,0,.55,1) infinite; }
@keyframes scan { 0% { top:-70px; } 100% { top:100%; } }
.sheet .cite { position:absolute; right:-6px; bottom:22%; font:600 11px 'Geist Mono',monospace; background:#141210; color:#F5C451; padding:6px 10px; border-radius:8px;
  box-shadow:0 10px 30px -8px rgba(0,0,0,.8); border:1px solid rgba(245,196,81,.4); animation: pop 6s 1.2s infinite; transform-origin:right center; }
@keyframes pop { 0%,15% { opacity:0; transform:translateX(8px) scale(.9); } 25%,85% { opacity:1; transform:none; } 100% { opacity:0; } }
@media (max-width: 860px) { .hero { grid-template-columns:1fr; gap:24px; } .sheet { max-width:300px; justify-self:center; } .hero h1 { font-size:40px; } .hero .gh { position:static; justify-self:start; } }
@media (prefers-reduced-motion: reduce) { .hero *, .sheet * { animation:none !important; } }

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
.dcard .ic { font:500 11px 'Geist Mono',monospace; letter-spacing:.1em; text-transform:uppercase; color:#F5C451; }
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
  #ask-row textarea { min-height:3.4em !important; line-height:1.45 !important; }
  .hero .chips .chip { font-size:11.5px; }
}
@media (max-width: 480px) {
  #ask-row { flex-direction:column !important; gap:10px !important; }
  #ask-row > * { width:100% !important; min-width:0 !important; flex:none !important; }
  #ask-btn { min-height:46px; }
}
.foot { text-align:center; color:var(--muted); font-size:12.5px; padding:18px 0 6px; }
.foot a { color:inherit; }
/* preview polish: quieter blocks, amber focus, hover depth */
.gradio-container { max-width: 1240px !important; }
.block, .form { border-radius:18px !important; }
.pill { background:rgba(255,255,255,.03); font-family:'Geist Mono',monospace; font-weight:500; font-size:12px; }
.pill.on .dot { background:#5BE3A6; box-shadow:0 0 0 4px rgba(91,227,166,.15), 0 0 10px #5BE3A6; }
button[role=tab] { color:#9A9287 !important; }
button[role=tab].selected { color:#F6F1E8 !important; }
button[role=tab].selected::after { background:#F5C451 !important; box-shadow:0 0 10px #F5C451; }
button.primary { box-shadow: 0 10px 30px -10px rgba(245,184,61,.7); transition: transform .2s, box-shadow .25s !important; }
button.primary:hover { transform: translateY(-1px); box-shadow: 0 16px 36px -10px rgba(245,184,61,.9); }
textarea:focus, input:focus { border-color: rgba(245,184,61,.6) !important; box-shadow: 0 0 0 4px rgba(245,184,61,.12) !important; }
.examples button, #examples button { background:rgba(255,255,255,.03) !important; border:1px solid rgba(255,255,255,.08) !important; transition: transform .2s, border-color .2s, background .2s !important; }
.examples button:hover, #examples button:hover { transform: translateY(-2px); border-color: rgba(245,184,61,.5) !important; background: rgba(245,184,61,.06) !important; }
.src, .field, .dcard { background:linear-gradient(180deg, rgba(255,255,255,.04), rgba(255,255,255,.015)); transition: transform .25s, border-color .25s, box-shadow .25s; }
.src:hover, .field:hover, .dcard:hover { transform: translateY(-2px); border-color: rgba(245,184,61,.35); box-shadow: 0 20px 40px -24px rgba(245,184,61,.5); }
.src .snip { border-inline-start-color: #F5C451; }
.empty { border-color: rgba(255,255,255,.1); }
.summary { background: linear-gradient(135deg, rgba(245,184,61,.08), rgba(124,201,192,.05)); }
.trace li:before { background:#F5C451; box-shadow:0 0 8px #F5C451; }
#chat { background: rgba(0,0,0,.25) !important; }
#chat code, .placeholder code, .message code { background: rgba(245,184,61,.12) !important; color:#F5C451 !important; border:0 !important; }
"""

TYPE_ICON = {"invoice": "Invoice", "contract": "Contract", "unknown": "Page"}
LANG_LABEL = {"en": "EN", "ar": "عربي", "mixed": "EN + عربي", "unknown": "?"}


def esc(text: Any) -> str:
    return html.escape("" if text is None else str(text))


def hero(n_docs: int, n_pages: int, repo_url: str) -> str:
    return f"""
<div class="hero">
  <div>
    <p class="kick">Document agent · English and Arabic</p>
    <h1>Ask your invoices and contracts. <em>Every answer shows its page.</em>
      <span class="ar" dir="rtl">اسأل مستنداتك بالعربية أو الإنجليزية</span></h1>
    <p>The agent reads English and Arabic invoices and contracts and pulls out key fields.
    Each claim cites its page, checked against what the agent read.</p>
    <div class="chips">
      <span class="chip">Keyword search with Arabic spelling fixes</span>
      <span class="chip">Gemini agent with tools</span>
      <span class="chip">Checked page citations</span>
      <span class="chip">Field extraction</span>
    </div>
    <div class="stats">
      <div class="stat"><b>{n_docs}</b><span>sample documents</span></div>
      <div class="stat"><b>{n_pages}</b><span>pages searched</span></div>
      <div class="stat"><b>$0</b><span>to run, free tier</span></div>
    </div>
  </div>
  <div class="sheet" aria-hidden="true">
    <div class="hd"><span>INVOICE INV-2041</span><span>p.1</span></div>
    <div class="ln" style="width:62%"></div><div class="ln" style="width:48%"></div>
    <div class="ar-ln">فاتورة ضريبية · المبلغ المستحق</div>
    <div class="ln" style="width:90%"></div><div class="ln hl" style="width:74%"></div>
    <div class="ln" style="width:84%"></div><div class="ln hl b" style="width:58%"></div>
    <div class="ln" style="width:92%"></div><div class="ln" style="width:66%"></div>
    <div class="ln hl c" style="width:80%"></div><div class="ln" style="width:40%"></div>
    <div class="tot"><span>Total due</span><span>SAR 18,975.00</span></div>
    <div class="scan"></div>
    <div class="cite">[invoice_ar.pdf p.1] checked</div>
  </div>
  <a class="gh" href="{esc(repo_url)}" target="_blank" rel="noopener">Source on GitHub</a>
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
        badge = ('<span class="badge ok">checked</span>' if c.verified
                 else '<span class="badge warn">not read by agent</span>')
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
