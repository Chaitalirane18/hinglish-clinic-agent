import json

from app.hinglish_datetime import normalise
from app.llm.rules_provider import decide
from app.schemas import Message, ToolCall

TODAY = "2026-12-18"


def u(text):
    n = normalise(text, TODAY)
    hint = ", ".join(x for x in (f"date={n.date}" if n.date else "", f"time={n.time}" if n.time else "") if x)
    return Message(role="user", content=text + (f"\n\n[normaliser hint: {hint}]" if hint else ""))


def a(text):
    return Message(role="assistant", content=text)


def tool(name, result):
    return [Message(role="assistant", content="", tool_calls=[ToolCall(id="x", name=name, arguments={})]),
            Message(role="tool", content=json.dumps(result), tool_call_id="x", name=name)]


def test_full_booking_flow():
    h = [u("mujhe kal shaam 5 baje appointment chahiye")]
    r = decide(h)
    assert "doctor" in r.reply_text and not r.tool_calls
    h += [a(r.reply_text), u("Dr Sharma")]
    r = decide(h)
    assert r.tool_calls[0].name == "check_availability"
    assert r.tool_calls[0].arguments == {"doctor": "Dr. Anita Sharma", "date": "2026-12-19", "time": "17:00"}
    h += tool("check_availability", {"ok": True, "requested_slot_free": True})
    r = decide(h)
    assert "naam" in r.reply_text
    h += [a(r.reply_text), u("Rahul Verma")]
    r = decide(h)
    assert "phone" in r.reply_text
    h += [a(r.reply_text), u("nau aath saat chhe paanch chaar teen do ek nau")]
    r = decide(h)
    assert "Rahul Verma" in r.reply_text and "Kya main ise book kar dun" in r.reply_text and not r.tool_calls
    h += [a(r.reply_text), u("haan theek hai")]
    r = decide(h)
    assert r.tool_calls[0].name == "book_appointment"
    assert r.tool_calls[0].arguments["phone"] == "9876543219" or r.tool_calls[0].arguments["phone"].isdigit()
    assert r.tool_calls[0].arguments["patient_name"] == "Rahul Verma"
    h += tool("book_appointment", {"ok": True, "doctor": "Dr. Anita Sharma", "date": "2026-12-19", "time": "17:00"})
    assert "confirm ho gaya" in decide(h).reply_text


def test_no_confirmation_means_no_write():
    h = [u("kal 10 baje Dr Mehta appointment"), *tool("check_availability", {"ok": True, "requested_slot_free": True}),
         a("Wo slot khaali hai. Aapka poora naam bata dijiye."), u("mera naam Amit Patel hai 9988776655")]
    r = decide(h)
    assert "Kya main ise book kar dun" in r.reply_text
    h += [a(r.reply_text), u("nahi")]
    r = decide(h)
    assert not r.tool_calls and "badalna" in r.reply_text


def test_slot_taken_offers_alternatives():
    h = [u("kal 10 baje Dr Sharma appointment"), *tool("check_availability", {"ok": True, "requested_slot_free": False, "free_slots": ["10:30", "11:00"]})]
    r = decide(h)
    assert "10:30" in r.reply_text and "samay" in r.reply_text


def test_info_intents_call_tool_and_answer():
    assert decide([u("clinic ka address kya hai")]).tool_calls[0].arguments == {"topic": "location"}
    assert decide([u("fees kitni hai")]).tool_calls[0].arguments == {"topic": "fees"}
    h = [u("clinic kitne baje khulta hai"), *tool("get_clinic_info", {"ok": True, "timings": "x"})]
    assert "10 baje" in decide(h).reply_text


def test_cancel_requires_phone_then_confirmation():
    r = decide([u("appointment cancel karna hai")])
    assert "phone" in r.reply_text
    h = [u("appointment cancel karna hai"), a(r.reply_text), u("9876543210")]
    r = decide(h)
    assert "Kya main ise cancel kar dun" in r.reply_text
    r = decide(h + [a(r.reply_text), u("haan")])
    assert r.tool_calls[0].name == "cancel_appointment" and r.tool_calls[0].arguments == {"appointment_id": "9876543210"}


def test_greeting_gets_help_text():
    assert "appointment" in decide([u("hello")]).reply_text


def test_date_and_time_survive_later_turns_without_hints():
    # history as the backend sends it: earlier user turns have NO normaliser hint attached
    h = [Message(role="user", content="kal subah 11 baje appointment chahiye"), a("Aap kis doctor se milna chahenge?"),
         Message(role="user", content="Dr Sharma")]
    r = decide(h, TODAY)
    assert r.tool_calls and r.tool_calls[0].arguments == {"doctor": "Dr. Anita Sharma", "date": "2026-12-19", "time": "11:00"}
