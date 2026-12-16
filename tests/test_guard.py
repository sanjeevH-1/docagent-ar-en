"""Shared Gemini limits: the demo key passes them, a visitor's own key does not."""
import types

import pytest

import app as appmod
from docagent import gemini_guard
from docagent.llm import GeminiLLM, LLMError


@pytest.fixture
def guard(tmp_path, monkeypatch):
    g = gemini_guard.Guard(str(tmp_path / "q.db"), "docs", daily_cap=2, ip_per_hour=2, ip_per_day=5)
    monkeypatch.setattr(appmod, "GUARD", g)
    monkeypatch.setenv("GEMINI_API_KEY", "demo-key-for-tests")
    return g


def req(ip):
    return types.SimpleNamespace(headers={"x-forwarded-for": ip}, client=types.SimpleNamespace(host="172.18.0.2"))


def test_visitor_limit_per_ip_on_demo_key(guard):
    assert appmod.visitor_ok(req("203.0.113.1"), "")[0]
    assert appmod.visitor_ok(req("203.0.113.1"), "")[0]
    ok, msg = appmod.visitor_ok(req("203.0.113.1"), "")
    assert not ok and msg == gemini_guard.BUSY_IP_HOUR
    assert appmod.visitor_ok(req("203.0.113.2"), "")[0]  # another visitor is fine


def test_own_key_is_not_limited(guard):
    for _ in range(5):
        assert appmod.visitor_ok(req("203.0.113.1"), "my-own-key")[0]
    assert appmod.get_llm("my-own-key", "").guard is None
    assert appmod.get_llm("", "").guard is guard


def test_ask_shows_busy_message_and_makes_no_call(guard, monkeypatch):
    for _ in range(2):
        appmod.visitor_ok(req("203.0.113.9"), "")
    monkeypatch.setattr(appmod, "DocAgent", lambda *a, **k: pytest.fail("no Gemini work when refused"))
    out = list(appmod.ask("total due?", [], appmod.new_store(), "", "", req("203.0.113.9")))
    assert "limit for the hour" in out[-1][0][-1]["content"]


class FakeModels:
    def __init__(self):
        self.n = 0

    def generate_content(self, **kw):
        self.n += 1
        return "ok"


def test_daily_cap_stops_calls_on_demo_key(guard):
    llm = GeminiLLM(api_key="demo-key-for-tests", guard=guard)
    llm.client = types.SimpleNamespace(models=FakeModels())
    assert llm._generate("hi", None) == "ok"
    assert llm._generate("hi", None) == "ok"
    with pytest.raises(LLMError, match="share of the free AI quota for today"):
        llm._generate("hi", None)
    assert llm.client.models.n == 2
