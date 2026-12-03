from docagent.agent import Answer, Citation, Step
from docagent.extract import Extraction, FieldValue
from docagent.ui import fields_html, sources_html, trace_html


def test_html_escapes_document_and_model_text():
    evil = "<script>alert(1)</script>"
    ans = Answer("x", [Citation(evil, 1, False, evil)], [Step("search_documents", {"query": evil}, evil)])
    ex = Extraction("doc.pdf", "invoice", "ar", {"total_amount": FieldValue(evil, 1, evil)}, summary_en=evil)
    for out in (sources_html(ans), trace_html(ans), fields_html(ex)):
        assert "<script>" not in out and "&lt;script&gt;" in out


def test_unverified_citation_is_flagged():
    ans = Answer("x", [Citation("a.pdf", 2, False, "t"), Citation("b.pdf", 1, True, "t")])
    out = sources_html(ans)
    assert "not read by agent" in out and "verified" in out
