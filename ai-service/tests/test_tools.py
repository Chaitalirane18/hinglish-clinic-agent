import json
import pathlib

import jsonschema
import pytest

from app.tools import TOOLS, sanitize_arguments, tool_specs

EXPECTED = {"check_availability", "book_appointment", "reschedule_appointment", "cancel_appointment", "get_clinic_info"}


def test_exact_tool_set():
    assert set(TOOLS) == EXPECTED


def test_backend_executor_knows_every_tool():
    src = (pathlib.Path(__file__).resolve().parents[2] / "backend/src/main/java/com/clinic/agent/service/ToolExecutor.java").read_text(encoding="utf-8")
    for name in EXPECTED:
        assert f'"{name}"' in src


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_schema_is_valid_json_schema(name):
    spec = TOOLS[name]
    assert spec["description"]
    jsonschema.Draft202012Validator.check_schema(spec["input_schema"])
    assert spec["input_schema"]["type"] == "object"
    assert spec["input_schema"]["additionalProperties"] is False
    json.dumps(spec)  # serialisable


@pytest.mark.parametrize(
    "name,required",
    [
        ("check_availability", {"doctor", "date"}),
        ("book_appointment", {"patient_name", "phone", "doctor", "date", "time"}),
        ("reschedule_appointment", {"appointment_id", "new_date", "new_time"}),
        ("cancel_appointment", {"appointment_id"}),
        ("get_clinic_info", {"topic"}),
    ],
)
def test_required_fields(name, required):
    assert set(TOOLS[name]["input_schema"]["required"]) == required


def test_valid_and_invalid_payloads():
    v = jsonschema.Draft202012Validator(TOOLS["book_appointment"]["input_schema"])
    ok = {"patient_name": "Rahul", "phone": "9876543210", "doctor": "Sharma", "date": "2026-12-19", "time": "17:00"}
    assert not list(v.iter_errors(ok))
    assert list(v.iter_errors({k: v_ for k, v_ in ok.items() if k != "time"}))
    assert list(v.iter_errors({**ok, "extra": 1}))


def test_clinic_info_topic_enum():
    v = jsonschema.Draft202012Validator(TOOLS["get_clinic_info"]["input_schema"])
    assert not list(v.iter_errors({"topic": "fees"}))
    assert list(v.iter_errors({"topic": "weather"}))


def test_tool_specs_filtering():
    assert [t["name"] for t in tool_specs(["cancel_appointment"])] == ["cancel_appointment"]
    assert len(tool_specs(None)) == 5


def test_sanitize_arguments_normalises_phrases():
    out = sanitize_arguments("book_appointment", {"doctor": "Sharma", "date": "kal", "time": "5 baje"}, "2026-12-18")
    assert out["date"] == "2026-12-19" and out["time"] == "17:00" and out["doctor"] == "Sharma"
    out = sanitize_arguments("reschedule_appointment", {"new_date": "parso", "new_time": "subah 10 bje"}, "2026-12-18")
    assert out["new_date"] == "2026-12-20" and out["new_time"] == "10:00"
    already = sanitize_arguments("check_availability", {"date": "2026-12-24", "time": "17:30"}, "2026-12-18")
    assert already == {"date": "2026-12-24", "time": "17:30"}
