from docagent.agent import DocAgent
from docagent.llm import ModelTurn, ScriptedLLM, ToolCall

AR_INV = "invoice_ar_alnakheel_INV-1445-0981.pdf"


def test_agent_runs_tools_and_verifies_citations(store):
    llm = ScriptedLLM([
        ModelTurn(calls=[ToolCall("search_documents", {"query": "الإجمالي المستحق", "document": "invoice_ar_alnakheel"})]),
        ModelTurn(text=f"The total due is SAR 48,875.00 [{AR_INV} p.1]. It is due on 2024-06-19 [{AR_INV} p.2]."),
    ])
    ans = DocAgent(store, llm).ask("What is the total on the Arabic invoice?")
    assert [s.tool for s in ans.steps] == ["search_documents"]
    assert "invoice_ar_alnakheel" in ans.steps[0].summary
    cites = {(c.document, c.page): c.verified for c in ans.citations}
    assert cites[(AR_INV, 1)] is True       # returned by the search
    assert cites[(AR_INV, 2)] is False      # never read: flagged
    assert not ans.all_verified


def test_read_page_tool_and_bad_arguments(store):
    llm = ScriptedLLM([
        ModelTurn(calls=[ToolCall("read_page", {"document": "nope.pdf", "page": 1}),
                         ToolCall("read_page", {"document": AR_INV, "page": 2})]),
        ModelTurn(text=f"Late payment costs 2% per month [{AR_INV} p.2]."),
    ])
    ans = DocAgent(store, llm).ask("Late fee?")
    assert ans.all_verified
    assert ans.steps[0].summary == "bad page"
    tool_msg = llm.seen[-1]["results"]
    assert "error" in tool_msg[0][1]
    assert "2%" in tool_msg[1][1]["text"]


def test_last_step_disables_tools(store):
    turns = [ModelTurn(calls=[ToolCall("list_documents", {})]) for _ in range(2)] + [ModelTurn(text="done")]
    llm = ScriptedLLM(turns)
    ans = DocAgent(store, llm, max_steps=3).ask("anything")
    assert ans.text == "done"
    assert llm.allow_tools is False


def test_extract_fields_tool_marks_pages_as_seen(store):
    llm = ScriptedLLM([
        ModelTurn(calls=[ToolCall("extract_fields", {"document": "contract_en_msa"})]),
        ModelTurn(text="Governed by English law [contract_en_msa_northwind_bluedune.pdf p.3]."),
    ], json_reply={"summary_en": "MSA", "fields": {
        "governing_law": {"value": "England and Wales", "page": 3, "evidence": "laws of England and Wales"}}})
    ans = DocAgent(store, llm).ask("Governing law?")
    assert ans.all_verified


def test_offline_mode_returns_cited_passages(store):
    ans = DocAgent(store, None).ask("governing law jurisdiction")
    assert ans.mode == "offline"
    assert ans.citations and ans.citations[0].document == "contract_en_msa_northwind_bluedune.pdf"
    assert "[contract_en_msa_northwind_bluedune.pdf p.3]" in ans.text


def test_search_without_query_returns_error(store):
    llm = ScriptedLLM([ModelTurn(calls=[ToolCall("search_documents", {"document": AR_INV})]), ModelTurn(text="ok")])
    ans = DocAgent(store, llm).ask("x")
    assert ans.steps[0].summary == "missing query"
    assert "error" in llm.seen[-1]["results"][0][1]
