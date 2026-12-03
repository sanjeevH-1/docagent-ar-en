from docagent.ingest import chunk_document


def test_samples_load_with_pages_and_languages(store):
    docs = {d["document"]: d for d in store.listing()}
    assert len(docs) == 5
    assert docs["invoice_ar_alnakheel_INV-1445-0981.pdf"]["language"] == "ar"
    assert docs["contract_en_msa_northwind_bluedune.pdf"]["pages"] == 3
    assert docs["invoice_bilingual_gulfstar_GS-7781.pdf"]["language"] == "mixed"
    assert {d["type"] for d in docs.values()} == {"invoice", "contract"}


def test_rtl_lines_are_reordered(store):
    page = store.docs["invoice_ar_alnakheel_INV-1445-0981.pdf"].pages[0].text
    assert "INV-1445-0981" in page
    assert "2024-05-20" in page


def test_chunks_stay_inside_their_page(store):
    for doc in store.docs.values():
        for c in chunk_document(doc, size=200, overlap=50):
            assert 1 <= c.page <= len(doc.pages)
            assert c.text and c.text[:20] in doc.pages[c.page - 1].text


def test_english_search_finds_contract_clause(store):
    hits = store.search("terminate for convenience notice")
    assert hits[0].chunk.doc_id == "contract_en_msa_northwind_bluedune.pdf"
    assert hits[0].chunk.page == 3


def test_arabic_search_with_spelling_variants(store):
    # Query written with أ / ة variants and no article; document uses others.
    hits = store.search("إنهاء عقد إشعار")
    assert hits[0].chunk.doc_id == "contract_ar_maintenance_alnakheel_alwaha.pdf"
    assert hits[0].chunk.page == 3


def test_search_can_be_limited_to_one_document(store):
    hits = store.search("VAT total", doc_id="invoice_bilingual_gulfstar_GS-7781.pdf")
    assert hits and all(h.chunk.doc_id == "invoice_bilingual_gulfstar_GS-7781.pdf" for h in hits)
