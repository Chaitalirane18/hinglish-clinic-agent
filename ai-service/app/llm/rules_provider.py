"""Offline, deterministic receptionist used when no LLM is configured (no API key). It follows the same rules as
the LLM prompt: one question at a time, check availability before offering, read back and wait for an explicit
yes before any write. State is rebuilt from the conversation history on every call, so it is stateless."""

from __future__ import annotations

import json
import re
from typing import Any

from ..hinglish_datetime import normalise
from ..schemas import Message, ToolCall
from .base import LLMResult

DOCTORS = {"sharma": "Dr. Anita Sharma", "mehta": "Dr. Rohan Mehta"}
DOC_WORDS = {"sharma": ("sharma", "anita", "physician", "general"), "mehta": ("mehta", "rohan", "skin", "derma", "chamdi")}
NUM = {"zero": 0, "shunya": 0, "ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "three": 3, "char": 4, "chaar": 4,
       "four": 4, "paanch": 5, "panch": 5, "five": 5, "chhe": 6, "chhah": 6, "six": 6, "saat": 7, "seven": 7,
       "aath": 8, "eight": 8, "nau": 9, "nine": 9}
YES = {"haan", "han", "ha", "haa", "yes", "yeah", "yep", "ok", "okay", "theek", "thik", "sahi", "confirm", "bilkul", "pakka", "ji", "kar", "kardo"}
NO = {"nahi", "nahin", "no", "mat", "ruko", "nope", "galat"}
NAME_STOP = {"hai", "hoon", "hu", "h", "mera", "naam", "name", "is", "my", "main", "bol", "raha", "rahi", "se", "ko", "aur", "and", "number", "phone", "the", "a"}
MONTHS = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

M_NAME, M_PHONE = "aapka poora naam", "phone number"
M_BOOK, M_RESCH, M_CANCEL = "Kya main ise book kar dun", "Kya main ise reschedule kar dun", "Kya main ise cancel kar dun"


def spoken_time(hhmm: str) -> str:
    h, m = int(hhmm[:2]), int(hhmm[3:])
    part = "subah" if h < 12 else "dopahar" if h < 16 else "shaam" if h < 19 else "raat"
    h12 = h % 12 or 12
    if m == 30:
        return f"{part} saadhe {h12} baje"
    return f"{part} {h12} baje" if m == 0 else f"{part} {h12}:{m:02d} baje"


def spoken_date(iso: str) -> str:
    import datetime as dt

    d = dt.date.fromisoformat(iso)
    return f"{d.day} {MONTHS[d.month]}, {DAYS[d.weekday()]}"


def _strip_hint(t: str) -> str:
    return t.split("\n\n[normaliser hint")[0].strip()


def _hint(t: str) -> tuple[str | None, str | None]:
    m = re.search(r"\[normaliser hint: ([^\]]*)\]", t)
    d = tm = None
    if m:
        for part in m.group(1).split(","):
            k, _, v = part.strip().partition("=")
            if k == "date":
                d = v
            elif k == "time":
                tm = v
    return d, tm


def _words(t: str) -> list[str]:
    return re.findall(r"[a-zA-Z]+", t.lower())


def _phone(text: str, awaiting: bool) -> str | None:
    digits = re.sub(r"\D", "", text)
    if len(digits) >= 10:
        return digits[-10:]
    if awaiting:
        seq = "".join(str(NUM[w]) for w in _words(text) if w in NUM)
        if len(digits + seq) >= 10:
            return (digits + seq)[-10:]
    return None


def _name(text: str, awaiting: bool) -> str | None:
    m = re.search(r"(?:mera naam|my name is|naam|name is|i am|this is)\s+([A-Za-z]+(?:\s+[A-Za-z]+)?)", text, re.I)
    cand = m.group(1).split() if m else (re.findall(r"[A-Za-z]+", text) if awaiting and len(text.split()) <= 5 else [])
    cand = [w for w in cand if w.lower() not in NAME_STOP and w.lower() not in YES | NO]
    return " ".join(w.capitalize() for w in cand[:2]) or None


def _intent(t: str) -> str | None:
    w = t.lower()
    if re.search(r"cancel|radd|hata", w):
        return "cancel"
    if re.search(r"reschedule|shift|badal|postpone|aage badha|change", w):
        return "reschedule"
    if re.search(r"fees?\b|charge|paise|kitna lag|consultation", w):
        return "fees"
    if re.search(r"timing|khulta|khule|khula|open|hours|band|lunch|kab tak|kitne baje tak", w):
        return "timings"
    if re.search(r"address|location|kahan|kahaan|where|pahunch|area|map", w):
        return "location"
    if re.search(r"book|appointment|milna|dikhana|dikha|slot|chahiye|lena|check ?up|doctor", w):
        return "book"
    return None


class _S:  # conversation state
    def __init__(self) -> None:
        self.intent: str | None = None
        self.doctor = self.date = self.time = self.name = self.phone = None
        self.checked: tuple | None = None
        self.pending: str | None = None
        self.awaiting: str | None = None
        self.prefix = ""
        self.done_text: str | None = None
        self.last_user_yes = self.last_user_no = False


def _replay(messages: list[Message], today: str | None = None) -> _S:
    s = _S()
    for m in messages:
        if m.role == "user":
            text = _strip_hint(m.content)
            d, tm = _hint(m.content)
            if d is None and tm is None:  # older turns carry no hint: derive it again from the words
                n = normalise(text, today)
                d, tm = n.date, n.time
            i = _intent(text)
            if i and not (s.pending and (set(_words(text)) & (YES | NO))):
                if i != s.intent:
                    s.pending = None
                s.intent = i
            for k, ws in DOC_WORDS.items():
                if any(w in text.lower() for w in ws):
                    s.doctor = k
            if d:
                s.date = d
            if tm:
                s.time = tm
            ph = _phone(text, s.awaiting == "phone")
            if ph:
                s.phone = ph
            nm = _name(text, s.awaiting == "name")
            if nm and (s.awaiting == "name" or re.search(r"naam|name|i am|this is", text, re.I)):
                s.name = nm
            ws = set(_words(text))
            s.last_user_yes = bool(ws & YES) and not (ws & NO)
            s.last_user_no = bool(ws & NO)
            s.awaiting = None
        elif m.role == "assistant":
            c = (m.content or "").lower()
            s.awaiting = "name" if M_NAME in c else "phone" if M_PHONE in c else None
            s.pending = "book" if M_BOOK.lower() in c else "reschedule" if M_RESCH.lower() in c else "cancel" if M_CANCEL.lower() in c else s.pending if not c else None
        elif m.role == "tool":
            try:
                r = json.loads(m.content)
            except ValueError:
                r = {}
            s.prefix, s.done_text = "", None
            s.pending = None
            if m.name == "check_availability":
                if r.get("ok") and r.get("requested_slot_free"):
                    s.checked = (s.doctor, s.date, s.time)
                elif r.get("ok"):
                    free = r.get("free_slots") or []
                    if free:
                        s.prefix = f"Maaf kijiye, wo slot khaali nahi hai. Us din ke khaali slots: {', '.join(free[:8])}. "
                    else:
                        s.prefix = "Maaf kijiye, us din koi slot khaali nahi hai. "
                        s.date = None
                    s.time = None
                else:
                    s.prefix = f"Maaf kijiye, {r.get('error', 'kuch gadbad ho gayi')}. "
                    s.date = s.time = None
            elif m.name in ("book_appointment", "reschedule_appointment", "cancel_appointment"):
                if r.get("ok"):
                    verb = {"book_appointment": "confirm ho gaya", "reschedule_appointment": "nayi date par shift ho gaya", "cancel_appointment": "cancel ho gaya"}[m.name]
                    dt_part = f": {r.get('doctor')}, {spoken_date(r['date'])}, {spoken_time(r['time'])}" if r.get("date") else ""
                    s.done_text = f"Aapka appointment {verb}{dt_part}. Dhanyavaad! Kuch aur madad chahiye?"
                else:
                    s.prefix = f"Maaf kijiye, {r.get('error', 'kuch gadbad ho gayi')}. "
                    s.time = None if m.name != "cancel_appointment" else s.time
                s.intent = None
            elif m.name == "get_clinic_info":
                s.done_text = _info_text(r)
                s.intent = None
    return s


def _info_text(r: dict[str, Any]) -> str:
    if not r.get("ok"):
        return f"Maaf kijiye, {r.get('error', 'jaankari nahi mili')}."
    if "timings" in r:
        return "Hamara clinic Somvar se Shanivar, subah 10 baje se dopahar 1 baje, aur dopahar 2 baje se shaam 6 baje tak khula rehta hai. Ravivar ko band rehta hai. Aur kuch madad chahiye?"
    if "address" in r:
        return f"Hamara clinic yahan hai: {r['address']}. Aur kuch madad chahiye?"
    if "fees" in r:
        parts = [f"{f['doctor']} ({f['specialization']}) ki fees {int(float(f['consultation_fee_inr']))} rupaye hai" for f in r["fees"]]
        return "; ".join(parts) + ". Aur kuch madad chahiye?"
    return "Aur kuch madad chahiye?"


def _call(name: str, args: dict[str, Any]) -> LLMResult:
    return LLMResult(tool_calls=[ToolCall(id=f"rule_{name}", name=name, arguments=args)])


def _say(text: str) -> LLMResult:
    return LLMResult(reply_text=text)


def decide(messages: list[Message], today: str | None = None) -> LLMResult:
    s = _replay(messages, today)
    last = messages[-1] if messages else None
    if last is not None and last.role == "tool" and s.done_text:
        return _say(s.done_text)
    if s.pending and last is not None and last.role == "user":
        if s.last_user_yes:
            if s.pending == "book":
                return _call("book_appointment", {"patient_name": s.name, "phone": s.phone, "doctor": DOCTORS[s.doctor], "date": s.date, "time": s.time})
            if s.pending == "reschedule":
                return _call("reschedule_appointment", {"appointment_id": s.phone, "new_date": s.date, "new_time": s.time})
            return _call("cancel_appointment", {"appointment_id": s.phone})
        if s.last_user_no:
            return _say("Theek hai. Aap kya badalna chahte hain? Naya din ya samay bata dijiye.")

    p = s.prefix
    ask = lambda q: _say(p + q)  # noqa: E731
    if s.intent in ("timings", "fees", "location"):
        return _call("get_clinic_info", {"topic": s.intent})
    if s.intent == "book":
        if not s.doctor:
            return ask("Zaroor, main madad karti hoon! Aap kis doctor se milna chahenge? Dr. Anita Sharma, General Physician, ya Dr. Rohan Mehta, Skin specialist?")
        if not s.date:
            return ask("Theek hai. Kis din aana chahenge?")
        if not s.time:
            return ask("Kis samay aana chahenge? Clinic subah 10 se dopahar 1 aur dopahar 2 se shaam 6 baje tak khula hai.")
        if s.checked != (s.doctor, s.date, s.time):
            return _call("check_availability", {"doctor": DOCTORS[s.doctor], "date": s.date, "time": s.time})
        if not s.name:
            return ask("Badhiya, wo slot khaali hai! Aapka poora naam bata dijiye.")
        if not s.phone:
            return ask(f"Dhanyavaad {s.name.split()[0]}! Ab aapka phone number bata dijiye.")
        return _say(f"Ek baar check kar leti hoon. Naam {s.name}, {DOCTORS[s.doctor]}, {spoken_date(s.date)}, {spoken_time(s.time)}. {M_BOOK}?")
    if s.intent in ("reschedule", "cancel"):
        if not s.phone:
            return ask("Zaroor. Aapka phone number bata dijiye, jis se appointment booked hai.")
        if s.intent == "cancel":
            return _say(f"Aapke number {s.phone} wala agla appointment cancel karna hai. {M_CANCEL}?")
        if not s.date:
            return ask("Naya appointment kis din rakhna hai?")
        if not s.time:
            return ask("Naya samay kya rakhen?")
        return _say(f"Aapke number {s.phone} wala appointment {spoken_date(s.date)}, {spoken_time(s.time)} par shift karna hai. {M_RESCH}?")
    return ask("Namaste, main Maya hoon! Main appointment book, reschedule ya cancel kar sakti hoon, aur timing, fees ya address bata sakti hoon. Aap kya karna chahenge? Medical salah ke liye doctor se milna behtar hoga.")


class RulesProvider:
    name = "rules"

    def complete(self, system: str, messages: list[Message], tools: list[dict[str, Any]]) -> LLMResult:
        m = re.search(r"TODAY is (\d{4}-\d{2}-\d{2})", system)
        return decide(messages, m.group(1) if m else None)


__all__ = ["RulesProvider", "decide", "normalise"]
