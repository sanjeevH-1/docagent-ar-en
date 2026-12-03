from fastapi.testclient import TestClient

from docagent.api import app

client = TestClient(app)


def test_health_and_documents():
    assert client.get("/health").json()["documents"] == 5
    names = [d["document"] for d in client.get("/documents").json()]
    assert "invoice_bilingual_gulfstar_GS-7781.pdf" in names


def test_fields_and_ask_offline():
    f = client.get("/documents/invoice_en_northwind_INV-2024-0417.pdf/fields").json()
    assert f["fields"]["total_amount"]["value"] == "9120.00"
    r = client.post("/ask", json={"question": "late payment fee"}).json()
    assert r["mode"] == "offline" and r["citations"]


def test_unknown_document_404():
    assert client.get("/documents/missing.pdf/fields").status_code == 404
