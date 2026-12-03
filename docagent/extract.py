"""Key-field extraction for invoices and contracts, each field with a page citation.

Two modes:
* LLM mode (Gemini): sends the page-tagged text with a JSON schema and gets
  back {value, page, evidence} per field. Dates and amounts are normalised.
* Heuristic mode (no API key): label + regex rules in English and Arabic.
  Less complete, but it keeps the demo and the tests working offline.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .ingest import Document
from .llm import LLM
from .text import normalize

INVOICE_FIELDS: dict[str, str] = {
    "invoice_number": "Invoice number / رقم الفاتورة",
    "invoice_date": "Issue date, ISO YYYY-MM-DD",
    "due_date": "Payment due date, ISO YYYY-MM-DD",
    "seller_name": "Supplier / seller legal name, as written",
    "seller_tax_id": "Supplier VAT / TRN / tax number",
    "buyer_name": "Customer / buyer legal name, as written",
    "buyer_tax_id": "Customer VAT / TRN / tax number",
    "currency": "ISO 4217 code, e.g. SAR, AED, GBP",
    "subtotal": "Amount before tax, digits only, e.g. 42500.00",
    "tax_rate": "Tax rate, e.g. 15%",
    "tax_amount": "Tax amount, digits only",
    "total_amount": "Total amount due including tax, digits only",
    "payment_terms": "Payment terms in one short English sentence",
}

CONTRACT_FIELDS: dict[str, str] = {
    "contract_title": "Title of the agreement, as written",
    "party_1": "First party name and role, e.g. 'Acme Ltd (Provider)'",
    "party_2": "Second party name and role",
    "effective_date": "Start / effective date, ISO YYYY-MM-DD",
    "end_date": "End date of the initial term, ISO YYYY-MM-DD",
    "term": "Length of the initial term, in English",
    "auto_renewal": "Does it renew automatically? 'yes' or 'no', plus period",
    "non_renewal_notice": "Notice needed to stop renewal, in English",
    "contract_value": "Total contract value with currency code, e.g. 'SAR 72000'",
    "payment_terms": "Payment terms in one short English sentence",
    "termination_notice": "Notice period to terminate, in English",
    "governing_law": "Governing law / jurisdiction, in English",
    "confidentiality_period": "How long confidentiality lasts, in English",
    "liability_cap": "Limitation of liability, in English",
}

INVOICE_WORDS = ["invoice", "tax invoice", "bill to", "فاتوره", "الفاتوره", "vat", "subtotal", "total due"]
CONTRACT_WORDS = ["agreement", "contract", "party", "parties", "governing law", "termination", "عقد", "العقد", "الطرف", "البند"]


@dataclass
class FieldValue:
    value: str | None
    page: int | None = None
    evidence: str | None = None


@dataclass
class Extraction:
    doc_id: str
    doc_type: str  # invoice | contract | unknown
    language: str
    fields: dict[str, FieldValue] = field(default_factory=dict)
    summary_en: str | None = None
    mode: str = "heuristic"

    def as_dict(self) -> dict[str, Any]:
        return {
            "document": self.doc_id,
            "type": self.doc_type,
            "language": self.language,
            "mode": self.mode,
            "summary_en": self.summary_en,
            "fields": {k: vars(v) for k, v in self.fields.items()},
        }

    def as_rows(self) -> list[list[Any]]:
        return [[k, v.value or "-", f"p.{v.page}" if v.page else "-", (v.evidence or "")[:120]] for k, v in self.fields.items()]


def classify(doc: Document) -> str:
    """Cheap keyword vote, no LLM call needed."""
    text = normalize(doc.full_text)
    inv = sum(text.count(w) for w in INVOICE_WORDS)
    con = sum(text.count(w) for w in CONTRACT_WORDS)
    if inv == con == 0:
        return "unknown"
    return "invoice" if inv >= con else "contract"


# ---------------------------------------------------------------------------
# LLM extraction
# ---------------------------------------------------------------------------
def _schema(fields: dict[str, str]) -> dict[str, Any]:
    fv = {
        "type": "object",
        "properties": {
            "value": {"type": ["string", "null"], "description": "Extracted value, or null if absent"},
            "page": {"type": ["integer", "null"], "description": "1-based page where the value appears"},
            "evidence": {"type": ["string", "null"], "description": "Short exact quote from the page"},
        },
        "required": ["value", "page", "evidence"],
    }
    props = {k: {**fv, "description": d} for k, d in fields.items()}
    return {
        "type": "object",
        "properties": {
            "fields": {"type": "object", "properties": props, "required": list(fields)},
            "summary_en": {"type": "string", "description": "Two-sentence English summary of the document"},
        },
        "required": ["fields", "summary_en"],
    }


EXTRACT_SYSTEM = (
    "You extract fields from business documents in English and/or Arabic. "
    "The text is split into '=== Page N ===' sections. For every field return the value, the page number "
    "it was found on, and a short exact quote (in the original language) as evidence. "
    "Never invent values: if a field is not in the document, return null for value, page and evidence. "
    "Normalise dates to YYYY-MM-DD and amounts to plain digits with a dot for decimals. "
    "Convert Arabic-Indic digits to 0-9. Keep names exactly as written."
)


def extract_llm(doc: Document, llm: LLM, doc_type: str | None = None) -> Extraction:
    doc_type = doc_type or classify(doc)
    fields = CONTRACT_FIELDS if doc_type == "contract" else INVOICE_FIELDS
    prompt = f"Document type: {doc_type}\nFile: {doc.doc_id}\n\n{doc.full_text[:60000]}"
    data = llm.json(EXTRACT_SYSTEM, prompt, _schema(fields))
    ex = Extraction(doc.doc_id, doc_type, doc.lang, mode=f"llm ({llm.name})", summary_en=data.get("summary_en"))
    raw = data.get("fields") or {}
    for k in fields:
        v = raw.get(k) or {}
        page = v.get("page")
        if not isinstance(page, int) or not (1 <= page <= len(doc.pages)):
            page = None  # drop citations that point outside the document
        ex.fields[k] = FieldValue(v.get("value"), page, v.get("evidence"))
    return ex


# ---------------------------------------------------------------------------
# Heuristic extraction (offline fallback)
# ---------------------------------------------------------------------------
_MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
DATE = rf"(\d{{4}}-\d{{2}}-\d{{2}}|\d{{2}}-\d{{2}}-\d{{4}}|\d{{1,2}}/\d{{1,2}}/\d{{4}}|\d{{1,2}} (?:{_MONTHS}) \d{{4}})"
AMOUNT = r"(\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d+\.\d{2})"
DOC_ID = r"(?<![A-Za-z0-9])([A-Z]{2,5}-[A-Z0-9-]{3,}[A-Z0-9])"
TAX_ID = r"(?<!\d)(\d{15}|GB ?\d{3} ?\d{4} ?\d{2})(?!\d)"

# field -> (label regex on normalised text, value regex, take: first|last|line)
_INV_RULES: dict[str, tuple[str, str, str]] = {
    "invoice_number": (r"invoice no|invoice number|رقم الفاتوره", DOC_ID, "first"),
    "invoice_date": (r"invoice date|تاريخ الفاتوره|^date|/ التاريخ", DATE, "first"),
    "due_date": (r"due date|تاريخ الاستحقاق", DATE, "first"),
    "seller_tax_id": (r"vat reg|trn|الرقم الضريبي", TAX_ID, "first"),
    "subtotal": (r"subtotal|المجموع قبل الضريبه|المجموع الفرعي", AMOUNT, "first"),
    "tax_amount": (r"vat \(|vat \d|ضريبه القيمه المضافه", AMOUNT, "first"),
    "total_amount": (r"total due|^total|الاجمالي المستحق|الاجمالي", AMOUNT, "last"),
    "payment_terms": (r"payment is due|payment terms|يستحق السداد|شروط الدفع:", r"(.+)", "line"),
}
_CON_RULES: dict[str, tuple[str, str, str]] = {
    "effective_date": (r"entered into on|effective date|ابرم هذا العقد|بتاريخ", DATE, "first"),
    "contract_value": (r"contract value|القيمه الاجماليه", AMOUNT, "first"),
    "termination_notice": (r"terminate for convenience|انهاء هذا العقد", r"(.+)", "line"),
    "governing_law": (r"governed by|يخضع هذا العقد", r"(.+)", "line"),
    "non_renewal_notice": (r"non-renewal|عدم التجديد", r"(.+)", "line"),
}
_CURRENCIES = [("GBP", r"\bgbp\b|£"), ("AED", r"\baed\b|درهم"), ("SAR", r"\bsar\b|ريال"), ("USD", r"\busd\b|\$"), ("EUR", r"\beur\b|€")]


def _find(doc: Document, label: str, value_re: str, take: str) -> FieldValue:
    for page in doc.pages:
        lines = page.text.splitlines()
        norm = [normalize(ln) for ln in lines]
        for i, ln in enumerate(norm):
            if not re.search(label, ln):
                continue
            if take == "line":
                # A sentence can wrap; join with the next line when it is short.
                text = lines[i] + (" " + lines[i + 1] if i + 1 < len(lines) and len(lines[i]) < 60 else "")
                return FieldValue(text.strip(), page.number, lines[i].strip())
            window = " ".join(lines[i : i + 3])
            found = re.findall(value_re, window, flags=re.IGNORECASE)
            if found:
                val = found[-1] if take == "last" and len(found) > 1 and value_re != AMOUNT else found[0]
                return FieldValue(val, page.number, lines[i].strip())
    return FieldValue(None)


def extract_heuristic(doc: Document, doc_type: str | None = None) -> Extraction:
    doc_type = doc_type or classify(doc)
    rules = _CON_RULES if doc_type == "contract" else _INV_RULES
    ex = Extraction(doc.doc_id, doc_type, doc.lang, mode="heuristic (offline)")
    for name, (label, value_re, take) in rules.items():
        ex.fields[name] = _find(doc, label, value_re, take)
    if doc_type == "invoice":
        text = normalize(doc.full_text)
        cur = next((code for code, pat in _CURRENCIES if re.search(pat, text)), None)
        ex.fields["currency"] = FieldValue(cur, 1 if cur else None)
        for key in ("subtotal", "tax_amount", "total_amount"):
            v = ex.fields[key].value
            if v:
                ex.fields[key].value = v.replace(",", "")
    return ex


def extract(doc: Document, llm: LLM | None = None) -> Extraction:
    return extract_llm(doc, llm) if llm is not None else extract_heuristic(doc)
