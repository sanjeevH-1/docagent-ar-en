import pytest

from docagent.extract import CONTRACT_FIELDS, classify, extract_heuristic, extract_llm
from docagent.llm import ScriptedLLM

EXPECTED_INVOICES = {
    "invoice_en_northwind_INV-2024-0417.pdf": {"invoice_number": "INV-2024-0417", "total_amount": "9120.00", "currency": "GBP", "tax_amount": "1520.00"},
    "invoice_ar_alnakheel_INV-1445-0981.pdf": {"invoice_number": "INV-1445-0981", "total_amount": "48875.00", "currency": "SAR", "due_date": "2024-06-19"},
    "invoice_bilingual_gulfstar_GS-7781.pdf": {"invoice_number": "GS-7781", "total_amount": "12967.50", "currency": "AED", "seller_tax_id": "100987654300003"},
}


@pytest.mark.parametrize("doc_id,expected", EXPECTED_INVOICES.items())
def test_heuristic_invoice_fields(store, doc_id, expected):
    ex = extract_heuristic(store.docs[doc_id])
    assert ex.doc_type == "invoice"
    for field, value in expected.items():
        assert ex.fields[field].value == value, field
        assert ex.fields[field].page == 1


def test_heuristic_contract_fields(store):
    en = extract_heuristic(store.docs["contract_en_msa_northwind_bluedune.pdf"])
    assert en.doc_type == "contract"
    assert en.fields["effective_date"].value == "1 February 2024"
    assert "England and Wales" in en.fields["governing_law"].value
    assert en.fields["governing_law"].page == 3

    ar = extract_heuristic(store.docs["contract_ar_maintenance_alnakheel_alwaha.pdf"])
    assert ar.fields["contract_value"].value == "72,000"
    assert ar.fields["contract_value"].page == 2
    assert "السعودية" in ar.fields["governing_law"].value


def test_classify(store):
    assert classify(store.docs["contract_ar_maintenance_alnakheel_alwaha.pdf"]) == "contract"
    assert classify(store.docs["invoice_ar_alnakheel_INV-1445-0981.pdf"]) == "invoice"


def test_llm_extraction_drops_out_of_range_pages(store):
    doc = store.docs["contract_en_msa_northwind_bluedune.pdf"]
    reply = {"summary_en": "An MSA.", "fields": {
        "governing_law": {"value": "England and Wales", "page": 3, "evidence": "laws of England and Wales"},
        "term": {"value": "24 months", "page": 99, "evidence": "x"},
    }}
    ex = extract_llm(doc, ScriptedLLM(json_reply=reply))
    assert set(ex.fields) == set(CONTRACT_FIELDS)
    assert ex.fields["governing_law"].page == 3
    assert ex.fields["term"].page is None  # page 99 does not exist
    assert ex.fields["party_1"].value is None
