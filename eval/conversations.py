"""Builds 20 scripted multi-turn conversations (14 book, 3 reschedule, 3 cancel) with machine-checkable outcomes."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
DOCTORS = [("Dr Sharma", "sharma"), ("Dr Mehta", "mehta")]


def workday(n: int, today: dt.date) -> dt.date:
    d, found = today, 0
    while found < n:
        d += dt.timedelta(days=1)
        if d.weekday() != 6:
            found += 1
    return d


def spoken_phone(phone: str) -> str:
    return " ".join(phone)


@dataclass
class Conversation:
    id: int
    kind: str  # book | reschedule | cancel
    turns: list[str]
    doctor_key: str
    phone: str
    name: str
    date: dt.date  # date that must hold the appointment at the end (cancel: original date)
    time: str  # HH:MM that must hold at the end
    setup: dict = field(default_factory=dict)  # reschedule/cancel: appointment created through the REST API first
    expect_outcome: str = "BOOKED"


def build(today: dt.date) -> list[Conversation]:
    out: list[Conversation] = []
    for i in range(14):
        label, key = DOCTORS[i % 2]
        date = workday(3 + i // 4, today)
        hour = 10 + (i // 2) % 2
        name, phone = f"Test Patient{i}", f"90000000{i:02d}"
        out.append(Conversation(
            id=len(out) + 1, kind="book", doctor_key=key, phone=phone, name=name, date=date, time=f"{hour:02d}:00",
            turns=[
                f"Namaste, mujhe {label} se {date.day} tareekh ko subah {hour} baje appointment chahiye",
                f"Mera naam {name.replace('Patient', 'Patient ')} hai aur mera number {spoken_phone(phone)} hai",
                "Haan, theek hai, book kar dijiye",
                "Haan, bilkul, confirm kar do",
            ],
        ))
    for i in range(3):
        label, key = DOCTORS[i % 2]
        old, new = workday(8 + i, today), workday(12 + i, today)
        phone = f"91111111{i:02d}"
        out.append(Conversation(
            id=len(out) + 1, kind="reschedule", doctor_key=key, phone=phone, name=f"Resched Patient{i}", date=new, time="15:00",
            setup={"date": old.isoformat(), "time": "14:00"}, expect_outcome="RESCHEDULED",
            turns=[
                f"Mera number {spoken_phone(phone)} hai, mujhe apna appointment {new.day} tareekh ko dopahar 3 baje shift karna hai",
                "Haan, kar dijiye",
                "Haan, theek hai, confirm",
            ],
        ))
    for i in range(3):
        label, key = DOCTORS[i % 2]
        old = workday(16 + i, today)
        phone = f"92222222{i:02d}"
        out.append(Conversation(
            id=len(out) + 1, kind="cancel", doctor_key=key, phone=phone, name=f"Cancel Patient{i}", date=old, time="14:30",
            setup={"date": old.isoformat(), "time": "14:30"}, expect_outcome="CANCELLED",
            turns=[
                f"Mera number {spoken_phone(phone)} hai, mujhe apna appointment cancel karna hai",
                "Haan, cancel kar dijiye",
                "Haan, pakka, cancel kar do",
            ],
        ))
    assert len(out) == 20
    return out
