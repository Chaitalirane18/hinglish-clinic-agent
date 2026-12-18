"""JSON-schema tool definitions the LLM may call. The ai-service only *returns* tool calls; the Spring Boot
backend executes them against the database (see ToolExecutor.java - keep the names in sync)."""

from __future__ import annotations

from typing import Any

from .hinglish_datetime import coerce_date, coerce_time

TOOLS: dict[str, dict[str, Any]] = {
    "check_availability": {
        "description": (
            "Check which appointment slots are free for a doctor on a date. If the caller has chosen a specific "
            "time, pass `time` too: the slot is then held for the caller for 2 minutes. ALWAYS call this before "
            "offering or confirming a time."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "doctor": {"type": "string", "description": "Doctor name or specialization, e.g. 'Dr. Sharma' or 'skin doctor'."},
                "date": {"type": "string", "description": "ISO date YYYY-MM-DD."},
                "time": {"type": "string", "description": "Optional 24h time HH:MM of the slot being proposed."},
            },
            "required": ["doctor", "date"],
            "additionalProperties": False,
        },
    },
    "book_appointment": {
        "description": (
            "Book an appointment. Call ONLY after you have read back patient name, doctor, date and time and the "
            "caller has explicitly said yes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "patient_name": {"type": "string"},
                "phone": {"type": "string", "description": "Caller's 10-digit mobile number."},
                "doctor": {"type": "string"},
                "date": {"type": "string", "description": "ISO date YYYY-MM-DD."},
                "time": {"type": "string", "description": "24h time HH:MM."},
            },
            "required": ["patient_name", "phone", "doctor", "date", "time"],
            "additionalProperties": False,
        },
    },
    "reschedule_appointment": {
        "description": (
            "Move an existing appointment to a new date/time. Call ONLY after the caller explicitly confirmed. "
            "`appointment_id` is the id from an earlier tool result; if unknown, pass the caller's phone number "
            "and the system will find their upcoming appointment."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "appointment_id": {"type": "string", "description": "Appointment UUID, or the caller's phone number."},
                "new_date": {"type": "string", "description": "ISO date YYYY-MM-DD."},
                "new_time": {"type": "string", "description": "24h time HH:MM."},
            },
            "required": ["appointment_id", "new_date", "new_time"],
            "additionalProperties": False,
        },
    },
    "cancel_appointment": {
        "description": (
            "Cancel an existing appointment. Call ONLY after the caller explicitly confirmed. `appointment_id` is "
            "the appointment UUID, or the caller's phone number if the id is unknown."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "appointment_id": {"type": "string", "description": "Appointment UUID, or the caller's phone number."},
            },
            "required": ["appointment_id"],
            "additionalProperties": False,
        },
    },
    "get_clinic_info": {
        "description": "Get clinic information: opening timings, consultation fees, or the address/location.",
        "input_schema": {
            "type": "object",
            "properties": {"topic": {"type": "string", "enum": ["timings", "fees", "location"]}},
            "required": ["topic"],
            "additionalProperties": False,
        },
    },
}

DATE_FIELDS = ("date", "new_date")
TIME_FIELDS = ("time", "new_time")


def tool_specs(names: list[str] | None = None) -> list[dict[str, Any]]:
    """Provider-neutral specs: [{name, description, input_schema}] for the enabled tools."""
    selected = [n for n in TOOLS if names is None or n in names]
    return [{"name": n, **TOOLS[n]} for n in selected]


def sanitize_arguments(name: str, args: dict[str, Any], today_iso: str | None) -> dict[str, Any]:
    """Deterministically fix date/time arguments the LLM left as phrases ("kal", "5 baje")."""
    out = dict(args)
    for f in DATE_FIELDS:
        if isinstance(out.get(f), str):
            out[f] = coerce_date(out[f], today_iso)
    for f in TIME_FIELDS:
        if isinstance(out.get(f), str):
            out[f] = coerce_time(out[f])
    return out
