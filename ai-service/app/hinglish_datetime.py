"""Deterministic Hinglish date/time normaliser.

Turns phrases such as "kal shaam 5 baje", "parso subah 10 bje", "agle somvar", "aaj dopahar 2 baje",
"15 tareekh", "next friday" into an ISO date (YYYY-MM-DD) and a 24h time (HH:MM), relative to a reference
"today" in Asia/Kolkata. No ML, no network: the LLM is *not* trusted to do calendar arithmetic.

Conventions (documented in the README):
  * "kal" always means tomorrow (this is a booking assistant; past references are not supported).
  * A bare weekday ("somvar", "friday") and "agle/next <weekday>" mean the next such day strictly AFTER today.
    "is/this <weekday>" may mean today.  "agle hafte <weekday>" is that weekday of the next Monday-Sunday week.
  * "15 tareekh" / "15th" = that day of the current month, or of the next month if it has already passed.
  * "5 January" with no year = the next occurrence of that date.
  * A time with no am/pm and no day-part uses clinic-hours logic: 1-6 -> afternoon (13-18), 7-11 -> morning,
    12 -> noon.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    IST: tzinfo = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:  # no tz database installed; India has no DST so a fixed offset is exact
    IST = timezone(timedelta(hours=5, minutes=30))

_DEVANAGARI_WORDS = {
    "परसों": "parso", "कल": "kal", "आज": "aaj", "सुबह": "subah", "दोपहर": "dopahar", "शाम": "shaam", "रात": "raat",
    "बजे": "baje", "तारीख": "tareekh", "सोमवार": "somvar", "मंगलवार": "mangalvar", "बुधवार": "budhvar",
    "गुरुवार": "guruvar", "शुक्रवार": "shukravar", "शनिवार": "shanivar", "रविवार": "ravivar", "अगले": "agle",
    "अगला": "agla", "हफ्ते": "hafte", "हफ़्ते": "hafte", "साढ़े": "saadhe", "साढे": "saadhe", "डेढ़": "dedh",
    "ढाई": "dhai", "सवा": "sawa", "पौने": "paune", "दिन": "din", "बाद": "baad",
}
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_NUM_WORDS = {
    "ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "three": 3, "char": 4, "chaar": 4, "four": 4,
    "paanch": 5, "panch": 5, "five": 5, "chhe": 6, "chhah": 6, "chah": 6, "six": 6, "saat": 7, "seven": 7,
    "aath": 8, "eight": 8, "nau": 9, "nine": 9, "das": 10, "ten": 10, "gyarah": 11, "gyaarah": 11,
    "eleven": 11, "barah": 12, "baarah": 12, "twelve": 12,
}

_WEEKDAYS = {
    0: ["somvar", "somwar", "somvaar", "sombar", "monday", "mon"],
    1: ["mangalvar", "mangalwar", "mangalvaar", "tuesday", "tues", "tue"],
    2: ["budhvar", "budhwar", "budhvaar", "wednesday", "wed"],
    3: ["guruvar", "guruwar", "guruvaar", "brihaspativar", "veervar", "virvar", "thursday", "thurs", "thur", "thu"],
    4: ["shukravar", "shukrawar", "shukrvar", "friday", "fri"],
    5: ["shanivar", "shaniwar", "shanivaar", "saturday", "sat"],
    6: ["ravivar", "raviwar", "ravivaar", "itwar", "itvar", "aitwar", "sunday", "sun"],
}
_WEEKDAY_LOOKUP = {name: idx for idx, names in _WEEKDAYS.items() for name in names}
_WEEKDAY_RE = "|".join(sorted(_WEEKDAY_LOOKUP, key=len, reverse=True))

_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5,
    "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
_MONTH_RE = "|".join(sorted(_MONTHS, key=len, reverse=True))

_DAYPARTS = {
    "am": ("subah", "subha", "savere", "savera", "morning"),
    "noon": ("dopahar", "dophar", "dopehar", "dupahar", "afternoon"),
    "eve": ("shaam", "sham", "shyam", "evening"),
    "night": ("raat", "night"),
}
_DAYPART_RE = "|".join(w for ws in _DAYPARTS.values() for w in ws)


@dataclass(frozen=True)
class Normalised:
    date: str | None  # YYYY-MM-DD
    time: str | None  # HH:MM (24h)


# --------------------------------------------------------------------------- helpers
def resolve_today(today_iso: str | None = None) -> date:
    """Reference date in Asia/Kolkata. Accepts a date, or a datetime (tz-aware values are converted to IST)."""
    if not today_iso:
        return datetime.now(IST).date()
    if len(today_iso) == 10:
        return date.fromisoformat(today_iso)
    dt = datetime.fromisoformat(today_iso.replace("Z", "+00:00"))
    return (dt.astimezone(IST) if dt.tzinfo else dt).date()


def _clean(text: str) -> str:
    t = text.lower().translate(_DEVANAGARI_DIGITS)
    for dev, rom in sorted(_DEVANAGARI_WORDS.items(), key=lambda kv: -len(kv[0])):
        t = t.replace(dev, f" {rom} ")
    t = t.replace("day after tomorrow", "parso").replace("p.m.", "pm").replace("a.m.", "am").replace("o'clock", "baje").replace("oclock", "baje")
    t = re.sub(r"\b(bje|bajey|bajke|bajae|baj)\b", "baje", t)
    t = re.sub(r"\b(tarikh|taareekh|tarik|tareekh)\b", "tareekh", t)
    t = re.sub(r"\b(parson|parsoo|parsho)\b", "parso", t)
    t = re.sub(r"\b(sava|sawa)\b", "sawa", t)
    t = re.sub(r"\b(hafta|haftey|week|weeks)\b", "hafte", t)
    t = re.sub(r"\b(days|day|dino)\b", "din", t)
    t = re.sub(r"(?<=\d)(am|pm)\b", r" \1", t)  # "5pm" -> "5 pm"
    t = re.sub(r"[^\w\s:./-]", " ", t)
    t = re.sub(r"\b(" + "|".join(_NUM_WORDS) + r")\b", lambda m: str(_NUM_WORDS[m.group(1)]), t)
    return re.sub(r"\s+", " ", t).strip()


def _add_months(d: date, n: int) -> tuple[int, int]:
    idx = d.year * 12 + (d.month - 1) + n
    return idx // 12, idx % 12 + 1


def _safe_date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


# --------------------------------------------------------------------------- dates
def normalise_date(text: str, today_iso: str | None = None) -> str | None:
    today = resolve_today(today_iso)
    t = _clean(text)
    d = _explicit_date(t, today) or _relative_date(t, today) or _weekday_date(t, today)
    return d.isoformat() if d else None


def _explicit_date(t: str, today: date) -> date | None:
    if m := re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t):
        return _safe_date(int(m[1]), int(m[2]), int(m[3]))
    if m := re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b(?!\s*(?:baje|am|pm))", t):
        day, month = int(m[1]), int(m[2])
        if m[3]:
            year = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
            return _safe_date(year, month, day)
        return _next_day_month(today, day, month)
    if m := re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:of\s+)?({_MONTH_RE})\b", t):
        return _next_day_month(today, int(m[1]), _MONTHS[m[2]])
    if m := re.search(rf"\b({_MONTH_RE})\s*(\d{{1,2}})(?:st|nd|rd|th)?\b", t):
        return _next_day_month(today, int(m[2]), _MONTHS[m[1]])
    if m := re.search(r"\b(\d{1,2})\s*(?:tareekh|(?:st|nd|rd|th))\b", t):
        return _next_day_of_month(today, int(m[1]))
    return None


def _next_day_month(today: date, day: int, month: int) -> date | None:
    for year in (today.year, today.year + 1):
        if (d := _safe_date(year, month, day)) and d >= today:
            return d
    return None


def _next_day_of_month(today: date, day: int) -> date | None:
    if not 1 <= day <= 31:
        return None
    for offset in range(0, 13):
        y, m = _add_months(today, offset)
        d = _safe_date(y, m, day)
        if d and d >= today:
            return d
    return None


def _relative_date(t: str, today: date) -> date | None:
    if re.search(r"\bday after tomorrow\b|\bparso\b", t):
        return today + timedelta(days=2)
    if re.search(r"\bnarso\b", t):
        return today + timedelta(days=3)
    if m := re.search(r"\b(\d{1,3})\s*(?:din|hafte)\s*(?:baad|mein|me|later|after|ke baad)\b", t):
        unit = 7 if "hafte" in m[0] else 1
        return today + timedelta(days=int(m[1]) * unit)
    if m := re.search(r"\bin\s+(\d{1,3})\s*(din|hafte)\b", t):
        return today + timedelta(days=int(m[1]) * (7 if m[2] == "hafte" else 1))
    if re.search(r"\b(?:tomorrow|tmrw|tomorow|kal)\b", t):
        return today + timedelta(days=1)
    if re.search(r"\b(?:aaj|today|abhi)\b", t):
        return today
    return None


def _weekday_date(t: str, today: date) -> date | None:
    m = re.search(rf"\b({_WEEKDAY_RE})\b", t)
    next_week = bool(re.search(r"\b(agle|agla|next)\s+hafte?\b", t))
    if not m:
        return today + timedelta(days=7) if next_week else None
    target = _WEEKDAY_LOOKUP[m[1]]
    if next_week:
        monday_next = today - timedelta(days=today.weekday()) + timedelta(days=7)
        return monday_next + timedelta(days=target)
    include_today = bool(re.search(r"\b(is|this|aane wale|aane wala)\s+" + re.escape(m[1]) + r"\b", t))
    delta = (target - today.weekday()) % 7
    if delta == 0 and not include_today:
        delta = 7
    return today + timedelta(days=delta)


# --------------------------------------------------------------------------- times
def _daypart(t: str) -> str | None:
    for part, words in _DAYPARTS.items():
        if re.search(r"\b(" + "|".join(words) + r")\b", t):
            return part
    return None


def normalise_time(text: str) -> str | None:
    t = _clean(text)
    h: int | None = None
    mins = 0
    meridiem: str | None = None

    if m := re.search(r"\b(\d{1,2}):(\d{2})\s*(am|pm)?\b", t):
        h, mins, meridiem = int(m[1]), int(m[2]), m[3]
    elif m := re.search(r"\b(\d{1,2})\.(\d{2})\s*(baje|am|pm)\b", t):
        h, mins = int(m[1]), int(m[2])
        meridiem = m[3] if m[3] in ("am", "pm") else None
    elif m := re.search(r"\bsaadhe\s+(\d{1,2})\b", t):
        h, mins = int(m[1]), 30
    elif m := re.search(r"\bsawa\s+(\d{1,2})\b", t):
        h, mins = int(m[1]), 15
    elif m := re.search(r"\bpaune\s+(\d{1,2})\b", t):
        h, mins = (int(m[1]) - 1) or 12, 45
    elif re.search(r"\bdedh\s+baje\b", t):
        h, mins = 1, 30
    elif re.search(r"\bdhai\s+baje\b", t):
        h, mins = 2, 30
    elif m := re.search(r"\b(\d{1,2})\s*(am|pm)\b", t):
        h, meridiem = int(m[1]), m[2]
    elif m := re.search(r"\b(\d{1,2})\s*baje(?:\s+(\d{1,2})\s*(?:min|minute|minutes|mins))?\b", t):
        h, mins = int(m[1]), int(m[2] or 0)
    elif m := re.search(r"\bat\s+(\d{1,2})\b(?!\s*(?:tareekh|din|hafte))", t):
        h = int(m[1])
    elif m := re.search(rf"\b(?:{_DAYPART_RE})\s+(\d{{1,2}})\b(?!\s*(?:tareekh|din|hafte|th|st|nd|rd|{_MONTH_RE}))", t):
        h = int(m[1])
    if h is None or not 0 <= mins <= 59 or not 0 <= h <= 24:
        return None

    part = _daypart(t)
    if meridiem == "am":
        h = 0 if h == 12 else h
    elif meridiem == "pm":
        h = h if h == 12 else h + 12 if h < 12 else h
    elif h >= 13 or h == 0:
        pass  # already 24h
    elif part == "am":
        h = 0 if h == 12 else h
    elif part == "noon":
        h = h + 12 if 1 <= h <= 6 else h
    elif part == "eve":
        h = h + 12 if h < 12 else h
    elif part == "night":
        h = h + 12 if 6 <= h <= 11 else (0 if h == 12 else h)
    else:  # clinic-hours heuristic
        h = h + 12 if 1 <= h <= 6 else h
    if h == 24:
        h = 0
    return f"{h:02d}:{mins:02d}"


def normalise(text: str, today_iso: str | None = None) -> Normalised:
    """Extract both the date and the time mentioned in an utterance."""
    return Normalised(normalise_date(text, today_iso), normalise_time(text))


def coerce_date(value: str, today_iso: str | None = None) -> str:
    """Return ISO date for a tool argument that may still be a phrase ("kal"); unchanged if unparseable."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        return value.strip()
    return normalise_date(value, today_iso) or value


def coerce_time(value: str) -> str:
    """Return HH:MM for a tool argument that may still be a phrase ("5 baje"); unchanged if unparseable."""
    if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value.strip()):
        return value.strip()
    return normalise_time(value) or value
