"""Builds utterances.jsonl. Hand-written by the project author (not recorded from real calls).
Reference "today" is Friday 2026-12-18, so relative dates have fixed expected values.
Slots: doctor in {sharma, mehta}; date ISO; time HH:MM 24h; patient_name; phone; topic."""
import json
import pathlib

TODAY = "2026-12-18"
S, M = "sharma", "mehta"
D = lambda **k: k  # noqa: E731

ROWS = [
    # ---------------- book (40)
    ("kal shaam 5 baje Dr Sharma se appointment book karni hai", "book", D(doctor=S, date="2026-12-19", time="17:00")),
    ("mujhe parso subah 10 baje skin doctor ko dikhana hai", "book", D(doctor=M, date="2026-12-20", time="10:00")),
    ("agle somvar Dr Mehta ke saath appointment chahiye", "book", D(doctor=M, date="2026-12-21")),
    ("aaj dopahar 2 baje ka slot milega kya Dr Sharma ka", "book", D(doctor=S, date="2026-12-18", time="14:00")),
    ("I want to book an appointment with Dr Sharma next friday at 11 am", "book", D(doctor=S, date="2026-12-25", time="11:00")),
    ("tomorrow morning 10 baje general physician ke paas appointment", "book", D(doctor=S, date="2026-12-19", time="10:00")),
    ("Dr Mehta ke liye 25 tareekh ko shaam 4 baje book kar do", "book", D(doctor=M, date="2026-12-25", time="16:00")),
    ("bhaiya kal subah 11 baje ka time de do Sharma sir ka", "book", D(doctor=S, date="2026-12-19", time="11:00")),
    ("mera naam Rahul Verma hai, kal 3 baje Dr Sharma se milna hai", "book", D(doctor=S, date="2026-12-19", time="15:00", patient_name="Rahul Verma")),
    ("appointment lena hai skin ke liye, budhvar ko shaam 5 baje", "book", D(doctor=M, date="2026-12-23", time="17:00")),
    ("Priya Singh bol rahi hoon, kal dopahar 12 baje ka slot chahiye Dr Mehta", "book", D(doctor=M, date="2026-12-19", time="12:00", patient_name="Priya Singh")),
    ("doctor sharma available hain kya shukravar ko 10 baje", "book", D(doctor=S, date="2026-12-25", time="10:00")),
    ("can I get an appointment tomorrow at 5 pm with the dermatologist", "book", D(doctor=M, date="2026-12-19", time="17:00")),
    ("agle hafte mangalvar subah 10 baje Dr Sharma", "book", D(doctor=S, date="2026-12-22", time="10:00")),
    ("mujhe Dr Mehta se milna hai 3 din baad shaam ko 4 baje", "book", D(doctor=M, date="2026-12-21", time="16:00")),
    ("book karo na Dr Sharma ke saath kal sham 4 bje", "book", D(doctor=S, date="2026-12-19", time="16:00")),
    ("hello, appointment chahiye tha, Dr Sharma, shanivar subah 11 baje", "book", D(doctor=S, date="2026-12-19", time="11:00")),
    ("next monday 3 pm Dr Mehta please", "book", D(doctor=M, date="2026-12-21", time="15:00")),
    ("kal ka koi slot khali hai Dr Sharma ke paas", "book", D(doctor=S, date="2026-12-19")),
    ("mujhe doctor ko dikhana hai kal subah", "book", D(date="2026-12-19")),
    ("ek appointment chahiye aaj shaam 5 baje general physician", "book", D(doctor=S, date="2026-12-18", time="17:00")),
    ("Imran Khan naam hai, 9012345678 number hai, kal 10 baje Dr Mehta", "book", D(doctor=M, date="2026-12-19", time="10:00", patient_name="Imran Khan", phone="9012345678")),
    ("Amit Patel here, number 9988776655, book Dr Sharma tomorrow 4:30 pm", "book", D(doctor=S, date="2026-12-19", time="16:30", patient_name="Amit Patel", phone="9988776655")),
    ("kal hi dikhana hai, subah 10 baje Dr Sharma ko", "book", D(doctor=S, date="2026-12-19", time="10:00")),
    ("Sneha Kulkarni, phone 9876501234, appointment 28 tareekh ko dopahar 3 baje", "book", D(date="2026-12-28", time="15:00", patient_name="Sneha Kulkarni", phone="9876501234")),
    ("can you book me with Dr Sharma on 22 December at 10:30", "book", D(doctor=S, date="2026-12-22", time="10:30")),
    ("saadhe 4 baje kal ka appointment Dr Mehta", "book", D(doctor=M, date="2026-12-19", time="16:30")),
    ("Dr Sharma ke liye dedh baje ka slot aaj", "book", D(doctor=S, date="2026-12-18", time="13:30")),
    ("mujhe check up karwana hai Dr Sharma se, guruvar subah 10 baje", "book", D(doctor=S, date="2026-12-24", time="10:00")),
    ("skin ki problem hai, doctor se milna hai, agle shukravar shaam 5 baje", "book", D(doctor=M, date="2026-12-25", time="17:00")),
    ("tomorrow 11:30 am Dr Sharma", "book", D(doctor=S, date="2026-12-19", time="11:30")),
    ("kal dopahar 2 baje Dr Mehta se appointment", "book", D(doctor=M, date="2026-12-19", time="14:00")),
    ("Rahul Verma, 9876543210, Dr Sharma, somvar subah 10 baje", "book", D(doctor=S, date="2026-12-21", time="10:00", patient_name="Rahul Verma", phone="9876543210")),
    ("ek slot dikhao Dr Mehta ke liye agle hafte", "book", D(doctor=M, date="2026-12-25")),
    ("appointment book kijiye dr sharma ke saath 24 tareekh subah 11 baje", "book", D(doctor=S, date="2026-12-24", time="11:00")),
    ("Dr Sharma se kal sham ko paanch baje milna hai", "book", D(doctor=S, date="2026-12-19", time="17:00")),
    ("mujhe kal subah das baje ka appointment chahiye", "book", D(date="2026-12-19", time="10:00")),
    ("book an appointment 3 din baad, 11 baje, Dr Mehta", "book", D(doctor=M, date="2026-12-21", time="11:00")),
    ("arre bhai kal ka appointment lagana hai, Mehta sahab, shaam 5.30 baje", "book", D(doctor=M, date="2026-12-19", time="17:30")),
    ("Dr Sharma tuesday 4 pm", "book", D(doctor=S, date="2026-12-22", time="16:00")),
    # ---------------- reschedule (15)
    ("mujhe apna appointment agle somvar ko shift karna hai", "reschedule", D(date="2026-12-21")),
    ("can I reschedule my appointment to next friday 11 am", "reschedule", D(date="2026-12-25", time="11:00")),
    ("appointment ka time change kar do, shaam 5 baje karna hai", "reschedule", D(time="17:00")),
    ("mera number 9876543210 hai, appointment 25 tareekh ko dopahar 2 baje reschedule kar do", "reschedule", D(phone="9876543210", date="2026-12-25", time="14:00")),
    ("reschedule my appointment to tomorrow 4 pm", "reschedule", D(date="2026-12-19", time="16:00")),
    ("appointment aage badhana hai, budhvar subah 10 baje", "reschedule", D(date="2026-12-23", time="10:00")),
    ("meri appointment kisi aur din rakh sakte hain?", "reschedule", D()),
    ("mujhe apni appointment ki date badalni hai", "reschedule", D()),
    ("Rahul Verma ka appointment guruvar ko shift kar dijiye shaam 4 baje", "reschedule", D(patient_name="Rahul Verma", date="2026-12-24", time="16:00")),
    ("reschedule appointment please, 28 december 10:30 am", "reschedule", D(date="2026-12-28", time="10:30")),
    ("appointment postpone karna hai agle hafte", "reschedule", D(date="2026-12-25")),
    ("meri appointment ko shanivar subah 11 baje kar do", "reschedule", D(date="2026-12-19", time="11:00")),
    ("can we move it to monday morning 10", "reschedule", D(date="2026-12-21", time="10:00")),
    ("doctor sharma wali appointment ka time badal do, 3 baje kar do", "reschedule", D(doctor=S, time="15:00")),
    ("appointment ko 3 din baad rakh do", "reschedule", D(date="2026-12-21")),
    # ---------------- cancel (12)
    ("mujhe apna appointment cancel karna hai", "cancel", D()),
    ("cancel my appointment please", "cancel", D()),
    ("mera number 9876543210 hai, appointment cancel kar do", "cancel", D(phone="9876543210")),
    ("kal wala appointment nahi aa paunga, cancel kar dijiye", "cancel", D(date="2026-12-19")),
    ("Priya Singh ka appointment radd kar do", "cancel", D(patient_name="Priya Singh")),
    ("appointment hata do mera, Dr Mehta wala", "cancel", D(doctor=M)),
    ("i need to cancel tomorrow's appointment", "cancel", D(date="2026-12-19")),
    ("main nahi aa sakta, appointment cancel karo", "cancel", D()),
    ("9123456780 se booked appointment cancel karna hai", "cancel", D(phone="9123456780")),
    ("shukravar ka appointment cancel kar dena", "cancel", D(date="2026-12-25")),
    ("cancel kar do bhai", "cancel", D()),
    ("appointment ko cancel karna hai, Dr Sharma ke saath tha", "cancel", D(doctor=S)),
    # ---------------- ask_timings (8)
    ("clinic kitne baje khulta hai", "ask_timings", D(topic="timings")),
    ("what are your clinic timings", "ask_timings", D(topic="timings")),
    ("aap log kab tak khule rehte ho", "ask_timings", D(topic="timings")),
    ("sunday ko clinic khula hai kya", "ask_timings", D(topic="timings")),
    ("shaam ko kitne baje tak doctor milte hain", "ask_timings", D(topic="timings")),
    ("opening hours kya hain", "ask_timings", D(topic="timings")),
    ("lunch break kab hota hai", "ask_timings", D(topic="timings")),
    ("kya clinic aaj khula hai", "ask_timings", D(topic="timings")),
    # ---------------- ask_fees (8)
    ("Dr Sharma ki fees kitni hai", "ask_fees", D(topic="fees")),
    ("consultation charge kya hai", "ask_fees", D(topic="fees")),
    ("how much is the consultation fee", "ask_fees", D(topic="fees")),
    ("skin doctor ki fees batao", "ask_fees", D(topic="fees")),
    ("check up ke kitne paise lagenge", "ask_fees", D(topic="fees")),
    ("fees kitni hai", "ask_fees", D(topic="fees")),
    ("what do you charge for a visit", "ask_fees", D(topic="fees")),
    ("Dr Mehta ka charge kitna hai", "ask_fees", D(topic="fees")),
    # ---------------- ask_location (7)
    ("clinic ka address kya hai", "ask_location", D(topic="location")),
    ("where is the clinic located", "ask_location", D(topic="location")),
    ("clinic kahan hai", "ask_location", D(topic="location")),
    ("location bhej do", "ask_location", D(topic="location")),
    ("kaise pahunchu clinic tak", "ask_location", D(topic="location")),
    ("aapka clinic kis area mein hai", "ask_location", D(topic="location")),
    ("address batana zara", "ask_location", D(topic="location")),
    # ---------------- unclear (10)
    ("hello", "unclear", D()),
    ("haan", "unclear", D()),
    ("kuch samajh nahi aaya", "unclear", D()),
    ("mera sar dard kar raha hai kaun si dawai lun", "unclear", D()),
    ("weather kaisa hai aaj", "unclear", D()),
    ("ok theek hai", "unclear", D()),
    ("hmm", "unclear", D()),
    ("kya aap mujhe sun pa rahe ho", "unclear", D()),
    ("mujhe bukhaar hai kya karun", "unclear", D()),
    ("wrong number", "unclear", D()),
]

assert len(ROWS) == 100, len(ROWS)
out = pathlib.Path(__file__).with_name("utterances.jsonl")
with out.open("w", encoding="utf-8") as f:
    for i, (text, intent, slots) in enumerate(ROWS, 1):
        f.write(json.dumps({"id": i, "text": text, "today_iso": TODAY, "intent": intent, "slots": slots}, ensure_ascii=False) + "\n")
print(f"wrote {len(ROWS)} utterances to {out}")
