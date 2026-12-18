from app.llm.anthropic_provider import to_anthropic_messages
from app.llm.base import LLMResult
from app.llm.openai_provider import to_openai_messages, to_openai_tools
from app.schemas import Message, ToolCall
from app.tools import tool_specs


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_metrics_endpoint(client):
    client.post("/agent", json={"user_text": "hello", "today_iso": "2026-12-18"})
    r = client.get("/metrics")
    assert r.status_code == 200 and "ai_stage_seconds" in r.text


def test_agent_injects_hint_and_system_prompt(client, fake):
    r = client.post("/agent", json={"history": [], "user_text": "kal shaam 5 baje appointment chahiye", "today_iso": "2026-12-18"})
    assert r.status_code == 200 and r.json()["reply_text"] == "Namaste!"
    system, messages, tools = fake.calls[0]
    assert "2026-12-18 (Friday)" in system
    assert "NEVER say a slot is available" in system
    assert "date=2026-12-19" in messages[-1].content and "time=17:00" in messages[-1].content
    assert {t["name"] for t in tools} == {"check_availability", "book_appointment", "reschedule_appointment", "cancel_appointment", "get_clinic_info"}


def test_agent_tool_call_args_are_normalised(client, fake):
    fake.next = LLMResult(tool_calls=[ToolCall(id="t1", name="check_availability", arguments={"doctor": "sharma", "date": "kal"})])
    body = client.post("/agent", json={"user_text": "kal ke liye slot", "today_iso": "2026-12-18"}).json()
    assert body["tool_calls"][0]["arguments"]["date"] == "2026-12-19"


def test_agent_filters_tools(client, fake):
    client.post("/agent", json={"user_text": "hi", "tools": ["get_clinic_info"]})
    assert [t["name"] for t in fake.calls[0][2]] == ["get_clinic_info"]


def test_agent_rejects_empty_conversation(client):
    assert client.post("/agent", json={"history": [], "user_text": "  "}).status_code == 400


def test_agent_llm_failure_is_502(client, fake):
    def boom(*a, **k):
        raise RuntimeError("down")

    fake.complete = boom
    assert client.post("/agent", json={"user_text": "hi"}).status_code == 502


def test_tts_unavailable_is_503(client, monkeypatch):
    from app import tts as tts_module

    def fail(text, settings):
        raise tts_module.TtsUnavailable("none")

    monkeypatch.setattr(tts_module, "synthesize", fail)
    assert client.post("/tts", json={"text": "hello"}).status_code == 503


def test_tts_ok(client, monkeypatch):
    from app import tts as tts_module

    monkeypatch.setattr(tts_module, "synthesize", lambda text, settings: b"RIFFfake")
    r = client.post("/tts", json={"text": "hello"})
    assert r.status_code == 200 and r.json()["audio_base64"] == "UklGRmZha2U="


HISTORY = [
    Message(role="user", content="slot dekho"),
    Message(role="assistant", content="", tool_calls=[ToolCall(id="a1", name="check_availability", arguments={"doctor": "x", "date": "2026-12-19"})]),
    Message(role="tool", content='{"ok":true}', tool_call_id="a1", name="check_availability"),
]


def test_anthropic_conversion_pairs_tool_use_and_result():
    msgs = to_anthropic_messages(HISTORY)
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]
    assert msgs[1]["content"][0]["type"] == "tool_use" and msgs[1]["content"][0]["id"] == "a1"
    assert msgs[2]["content"][0] == {"type": "tool_result", "tool_use_id": "a1", "content": '{"ok":true}'}


def test_anthropic_merges_consecutive_roles():
    msgs = to_anthropic_messages([Message(role="user", content="a"), Message(role="user", content="b")])
    assert len(msgs) == 1 and len(msgs[0]["content"]) == 2


def test_openai_conversion():
    msgs = to_openai_messages("SYS", HISTORY)
    assert msgs[0] == {"role": "system", "content": "SYS"}
    assert msgs[2]["tool_calls"][0]["function"]["name"] == "check_availability"
    assert msgs[3] == {"role": "tool", "tool_call_id": "a1", "content": '{"ok":true}'}
    tools = to_openai_tools(tool_specs(["cancel_appointment"]))
    assert tools[0]["function"]["parameters"]["required"] == ["appointment_id"]


def test_nlu_extracts_and_normalises(client, fake):
    fake.next = LLMResult(tool_calls=[ToolCall(id="n1", name="record_intent", arguments={"intent": "book", "doctor": "Sharma", "date": "kal", "time": "5 baje"})])
    r = client.post("/nlu", json={"text": "kal 5 baje Sharma", "today_iso": "2026-12-18"}).json()
    assert r == {"intent": "book", "slots": {"doctor": "Sharma", "date": "2026-12-19", "time": "17:00"}}


def test_nlu_without_tool_call_is_unclear(client, fake):
    fake.next = LLMResult(reply_text="hmm")
    assert client.post("/nlu", json={"text": "hello"}).json()["intent"] == "unclear"
