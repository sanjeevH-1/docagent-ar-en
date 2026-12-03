"""Load PDFs (and page images) into page-level records, then chunk them.

Every chunk keeps the document id and 1-based page number, which is what
lets the agent cite "[file.pdf p.2]" and lets the UI show that page.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pymupdf

from .text import clean_extracted, detect_language

# A page with fewer real characters than this is treated as scanned (no text layer).
MIN_TEXT_CHARS = 25

OcrFn = Callable[[bytes], str]  # PNG bytes -> transcribed text


@dataclass
class Page:
    doc_id: str
    number: int  # 1-based
    text: str
    lang: str
    ocr: bool = False


@dataclass
class Document:
    doc_id: str  # file name, used in citations
    path: Path
    pages: list[Page] = field(default_factory=list)
    sha1: str = ""

    @property
    def lang(self) -> str:
        langs = {p.lang for p in self.pages if p.lang != "unknown"}
        if not langs:
            return "unknown"
        return langs.pop() if len(langs) == 1 else "mixed"

    @property
    def full_text(self) -> str:
        return "\n\n".join(f"=== Page {p.number} ===\n{p.text}" for p in self.pages)


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    page: int
    text: str


_AR = "\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF"
_SEPARATOR_SPAN = re.compile(r"^[,.\-/:]+$")
_DIGIT_RUN = re.compile(r"(\d[\d,.\-/:%]*\d%?|\d%?)")


def _fix_rtl_span(text: str) -> str:
    """Inside one span, number runs and Arabic runs come out in visual order; swap them back."""
    if not re.search(f"[{_AR}]", text) or not re.search(r"\d", text):
        return text
    return "".join(reversed([p for p in _DIGIT_RUN.split(text) if p]))


def page_text(page: "pymupdf.Page") -> str:
    """Extract text in logical reading order.

    PDF writers store right-to-left lines as visually ordered runs: an Arabic
    sentence with a date in it comes out as "...من01-04-2024أبرم". For lines that
    are mostly Arabic we put the spans back in right-to-left order, which fixes
    dates, amounts and brackets. Left-to-right lines are kept as extracted.
    """
    lines: list[str] = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = line["spans"]
            raw = "".join(s["text"] for s in spans)
            if detect_language(raw) == "ar":
                # Group neighbouring Latin/number spans (a date split as "2024","-","05")
                # so they keep their left-to-right order, then reverse the groups.
                groups: list[list[str]] = []
                for sp in sorted(spans, key=lambda s: s["bbox"][0]):
                    t = sp["text"]
                    ltr = not re.search(f"[{_AR}]", t) and bool(re.search(r"[A-Za-z0-9]", t))
                    sep = bool(_SEPARATOR_SPAN.match(t))
                    numeric = ltr or (sep and bool(groups) and groups[-1][0] == "num")
                    if numeric and groups and groups[-1][0] == "num":
                        groups[-1].append(sp["text"])
                    else:
                        groups.append(["num" if numeric else "txt", sp["text"]])
                raw = "".join(_fix_rtl_span("".join(g[1:])) for g in reversed(groups))
            lines.append(raw)
        lines.append("")
    return "\n".join(lines)


def render_page_png(path: Path, page_number: int, zoom: float = 2.0) -> bytes:
    with pymupdf.open(path) as pdf:
        pix = pdf[page_number - 1].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        return pix.tobytes("png")


def load_document(path: str | Path, ocr: OcrFn | None = None) -> Document:
    """Read a PDF or image. Pages without a text layer go to `ocr` if one is given."""
    path = Path(path)
    data = path.read_bytes()
    doc = Document(doc_id=path.name, path=path, sha1=hashlib.sha1(data).hexdigest())
    is_image = path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}

    with pymupdf.open(path) as pdf:
        for i, pg in enumerate(pdf, start=1):
            text = "" if is_image else clean_extracted(page_text(pg))
            used_ocr = False
            if len(re.sub(r"\s", "", text)) < MIN_TEXT_CHARS and ocr is not None:
                png = pg.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png")
                text = clean_extracted(ocr(png))
                used_ocr = True
            doc.pages.append(Page(doc.doc_id, i, text, detect_language(text), used_ocr))
    return doc


def chunk_document(doc: Document, size: int = 700, overlap: int = 150) -> list[Chunk]:
    """Split each page into overlapping character windows, breaking on line ends.

    Chunks never cross a page boundary, so each one has exactly one page to cite.
    """
    chunks: list[Chunk] = []
    for page in doc.pages:
        text = page.text
        if not text:
            continue
        start, n = 0, 0
        while start < len(text):
            end = min(start + size, len(text))
            if end < len(text):
                nl = text.rfind("\n", start + size // 2, end)
                if nl != -1:
                    end = nl
            chunks.append(Chunk(f"{doc.doc_id}#p{page.number}c{n}", doc.doc_id, page.number, text[start:end].strip()))
            n += 1
            if end >= len(text):
                break
            start = max(end - overlap, start + 1)
    return chunks
