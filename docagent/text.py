"""Text helpers for English and Arabic: normalisation, tokenising, language guess.

Arabic search breaks easily on spelling variants (أ/إ/آ/ا, ة/ه, ى/ي), diacritics,
tatweel and Arabic-Indic digits. We normalise all of these on both the index
side and the query side so that BM25 matches what a person would call "the same word".
"""

from __future__ import annotations

import re
import unicodedata

_AR_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_TATWEEL = "\u0640"
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_ARABIC_CHAR = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_LATIN_CHAR = re.compile(r"[A-Za-z]")
_TOKEN = re.compile(r"\d+(?:\.\d+)?|[\w\u0600-\u06FF]+", re.UNICODE)

# Light Arabic prefix stripping: conjunction/preposition + definite article.
_AR_PREFIXES = ("وبال", "وال", "بال", "كال", "فال", "لل", "ال")

_EN_STOP = {
    "a", "an", "the", "of", "to", "in", "on", "for", "and", "or", "is", "are", "was", "be",
    "by", "with", "as", "at", "this", "that", "it", "its", "from", "what", "which", "who",
    "when", "how", "does", "do", "any", "there", "under", "per", "will", "shall",
}
_AR_STOP = {
    "في", "من", "على", "الى", "عن", "ما", "هل", "هو", "هي", "او", "و", "ان", "مع", "هذا",
    "هذه", "التي", "الذي", "كل", "اي", "لا", "قد", "كان", "تم", "بعد", "قبل",
}


def normalize_arabic(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)  # folds presentation forms (ﻻ -> لا)
    text = _AR_DIACRITICS.sub("", text).replace(_TATWEEL, "")
    text = re.sub("[إأآٱ]", "ا", text)
    text = text.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return text.translate(_AR_DIGITS)


def normalize(text: str) -> str:
    return normalize_arabic(text).lower()


def _stem_ar(tok: str) -> str:
    for p in _AR_PREFIXES:
        if tok.startswith(p) and len(tok) - len(p) >= 2:
            return tok[len(p):]
    return tok


def tokenize(text: str) -> list[str]:
    """Tokens for BM25. Numbers are kept and thousands separators dropped (42,500 -> 42500)."""
    text = re.sub(r"(?<=\d),(?=\d{3})", "", normalize(text))
    out = []
    for tok in _TOKEN.findall(text):
        if tok in _EN_STOP or tok in _AR_STOP:
            continue
        if _ARABIC_CHAR.search(tok):
            tok = _stem_ar(tok)
        elif "." in tok and tok[0].isdigit():
            out.append(tok.split(".")[0])  # "48875.00" also matches a query for "48875"
        out.append(tok)
    return out


def detect_language(text: str) -> str:
    """Return 'ar', 'en' or 'mixed' from the share of Arabic vs Latin letters."""
    ar = len(_ARABIC_CHAR.findall(text))
    en = len(_LATIN_CHAR.findall(text))
    total = ar + en
    if total == 0:
        return "unknown"
    share = ar / total
    if share > 0.7:
        return "ar"
    if share < 0.15:
        return "en"
    return "mixed"


def clean_extracted(text: str) -> str:
    """Tidy PDF text: NFKC, drop stray spaces before Arabic diacritics, collapse blank runs."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r" +([ً-ٟ])", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
