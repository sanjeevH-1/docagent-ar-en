---
title: Bilingual Document AI Agent
emoji: 📄
colorFrom: blue
colorTo: green
sdk: gradio
sdk_version: 6.33.0
python_version: "3.12"
app_file: app.py
pinned: false
license: mit
short_description: Q&A and field extraction for EN/AR invoices and contracts
---

# Bilingual Document AI Agent (English and Arabic)

An AI agent that reads **English and Arabic invoices and contracts**, **extracts key fields**, and **answers
questions with page citations**. It runs on the **free Gemini API tier** and deploys to a **free Hugging Face
Space**, so it costs nothing to run.

[![tests](https://github.com/sanjeevH-1/docagent-ar-en/actions/workflows/tests.yml/badge.svg)](https://github.com/sanjeevH-1/docagent-ar-en/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.12-blue)
![license](https://img.shields.io/badge/license-MIT-green)

![Ask tab: an Arabic question answered with cited pages](docs/screenshot_ask.png)

## What it does

| | |
|---|---|
| **Reads** | Digital PDFs in English, Arabic or both. Scanned pages and photos are transcribed by Gemini vision. |
| **Extracts** | 13 invoice fields (number, dates, seller/buyer, tax IDs, subtotal, VAT, total, terms...) and 14 contract fields (parties, term, renewal, value, termination notice, governing law, liability cap...). Each value comes with the **page** and an **exact quote** as evidence. Results download as JSON. |
| **Answers** | Ask in English or Arabic. A Gemini **function-calling agent** searches, reads pages and pulls extracted fields, then answers with citations like `[contract_en_msa.pdf p.3]`. |
| **Checks itself** | Every citation is checked against the pages the agent's tools actually returned. A citation the model made up is flagged ⚠️ instead of shown as fact. The cited page images appear next to the answer. |
| **Works without a key** | Offline mode: Arabic-aware keyword search plus rule-based extraction. The demo never breaks when the free quota runs out. |

![Extract tab: fields from the Arabic contract, each with a page](docs/screenshot_extract.png)

## Architecture

![Architecture diagram](docs/architecture.png)

<sub>Diagram source: [`docs/architecture.mmd`](docs/architecture.mmd) (Mermaid).</sub>

**1. Ingest** ([`docagent/ingest.py`](docagent/ingest.py)): PyMuPDF reads the text layer page by page. PDF
writers store right-to-left lines as visually ordered runs, so a sentence like *"أُبرم هذا العقد بتاريخ 2024-04-01"*
comes out scrambled. The loader puts Arabic lines back into logical order (span by span, keeping numbers and
Latin IDs intact). Pages with no text layer go to Gemini vision for transcription.

**2. Index** ([`docagent/text.py`](docagent/text.py), [`docagent/index.py`](docagent/index.py)): chunks never
cross a page, so every passage has exactly one page to cite. Text is normalised for Arabic search (أ/إ/آ → ا,
ة → ه, ى → ي, diacritics, tatweel, Arabic-Indic digits, light prefix stripping for و/ب/ال). Then a **BM25** index
is built. BM25 was a deliberate choice over embeddings:
* it runs locally, so it uses **no API quota** (the Gemini free tier is small);
* invoices and contracts are full of exact tokens (invoice numbers, amounts, names), where keyword search is strong;
* the agent handles cross-language questions: the system prompt tells it to search in both English and Arabic.

**3. Agent** ([`docagent/agent.py`](docagent/agent.py)): a plain, readable function-calling loop with no
framework. The tools are `list_documents`, `search_documents`, `read_page` and `extract_fields`. The loop
stops after 6 steps. On the last step tool calls are switched off, which forces an answer.

**4. Extraction** ([`docagent/extract.py`](docagent/extract.py)): Gemini structured output with a JSON schema.
Each field returns `{value, page, evidence}`. Pages outside the document are discarded. Without a key, rule-based
extraction runs instead, using labels in English and Arabic.

**5. LLM layer** ([`docagent/llm.py`](docagent/llm.py)): the agent depends on a tiny `LLM` interface, not on
the Gemini SDK. That has two benefits:
* the tests drive the whole agent loop offline with a scripted fake model;
* swapping in another free model (a local model, another API) means one new class.

Rate-limit errors (`429`) are retried with backoff, then shown as a clear message in the UI.

**6. Interfaces**: a Gradio app ([`app.py`](app.py), the Space entry point) and a FastAPI REST API
([`docagent/api.py`](docagent/api.py)). Each visitor to the Gradio app gets their own document store, so
uploads are never shared between users.

## Quick start (local)

```bash
git clone https://github.com/sanjeevH-1/docagent-ar-en.git
cd docagent-ar-en
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# optional, for the full agent: a free key from https://aistudio.google.com/apikey
export GEMINI_API_KEY="your-key"                        # Windows: set GEMINI_API_KEY=your-key

python app.py                                           # http://localhost:7860
```

You can also paste a key into the app under **⚙️ Gemini settings**. It is kept only for that browser session.
To change the model, set `GEMINI_MODEL` or edit the Model box. The default is `gemini-3.5-flash-lite`. Any model
your key can use on the free tier works. See the per-model limits on your
[AI Studio rate-limit page](https://aistudio.google.com/rate-limit).

### REST API

```bash
uvicorn docagent.api:app --reload          # docs at http://localhost:8000/docs
curl -X POST localhost:8000/ask -H 'Content-Type: application/json' \
     -d '{"question": "What is the governing law of the Arabic contract?"}'
curl localhost:8000/documents/invoice_ar_alnakheel_INV-1445-0981.pdf/fields
curl -F file=@my_invoice.pdf localhost:8000/documents
```

### Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

The 24 tests run fully offline: no API key, no network. They cover Arabic normalisation, right-to-left
re-ordering, search in both languages, field extraction for every sample, the agent loop (tool calls, bad
arguments, step limit, citation checks) and the REST API. GitHub Actions runs them on every push.

## Deploy to Hugging Face Spaces (free)

The repo is already set up as a Gradio Space. The YAML block at the top of this README is the Space config.

1. Create a new Space at <https://huggingface.co/new-space>. Choose **Gradio** as the SDK and the free
   **CPU basic** hardware.
2. Upload the code with the Hugging Face CLI. It handles the binary sample PDFs and images, which a plain
   `git push` to a Space rejects unless Git LFS/Xet is set up:
   ```bash
   pip install -U huggingface_hub
   hf auth login                      # paste a write token from https://huggingface.co/settings/tokens
   hf upload <hf-username>/docagent-ar-en . . --repo-type=space \
      --exclude ".git/*" ".github/*" "tests/*" "*.pyc"
   ```
3. Optional: add `GEMINI_API_KEY` under **Settings → Variables and secrets**.
   * **No secret**: visitors run offline mode or paste their own key. Your quota is never used.
   * **With a secret**: every visitor shares your free-tier quota. That works for a demo but can hit rate limits.

The Space builds from `requirements.txt` and starts `app.py`.

## Sample data

The [`data/samples/`](data/samples) folder holds five **synthetic** documents: English, Arabic and
bilingual invoices and contracts. All names, tax numbers, IBANs and amounts are made up. They contain no client
data and are released under CC0. [`scripts/make_samples.py`](scripts/make_samples.py) regenerates them.
See [`data/samples/README.md`](data/samples/README.md) for details.

Try these:
* *What is the total amount due on the Arabic invoice, and when is it due?*
* *Compare the termination notice periods in the two contracts.*
* *ما هي مدة عقد الصيانة وكم قيمته؟*
* *Which invoices charge VAT, and at what rate?*

## Limitations and next steps

* Retrieval is keyword-only. Paraphrased questions depend on the agent picking good search terms. Next step: a
  hybrid with a small local multilingual embedding model.
* The right-to-left fix is a heuristic. Complex mixed-direction tables can still come out in an odd order. The
  LLM usually copes, and Gemini vision can re-read a page.
* Rule-based (offline) extraction covers the common fields only. LLM mode is much more complete.
* There is no evaluation set yet. Next step: labelled questions and fields, scored for exact match and citation accuracy.

## Privacy

Use only documents you are allowed to share. On the free tier, Google may use prompts to improve its products.
That is fine for the synthetic samples here, but **do not upload confidential or client documents** to the
public demo.

## License

The code is MIT licensed ([LICENSE](LICENSE)). The sample documents are CC0. Note that
[PyMuPDF](https://pymupdf.readthedocs.io/) is licensed under AGPL-3.0. Because this project's full source is
public, it meets that license's source-sharing terms. If you build a closed-source product on this code, swap
PyMuPDF for a permissively licensed parser such as `pypdfium2`, or buy a commercial PyMuPDF license.
