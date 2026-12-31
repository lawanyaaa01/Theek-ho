from datetime import timedelta

import pytest

from app.models import CheckKind, PatientProfile, Reading, SugarMoment, utc_now
from app.services import schedule
from app.services.home_checks import find_insights
from app.services.reading_advice import advise
from app.services.reminders import send_reminders


async def join(patient, helper, role):
    invite = await patient.call("POST", "/care/invites", 201, json={"role": role})
    await helper.call("POST", "/care/invites/accept", json={"code": invite["code"]})


@pytest.mark.parametrize(
    ("systolic", "diastolic", "level"),
    [
        (118, 76, "ok"),
        (124, 76, "watch"),
        (118, 84, "watch"),
        (142, 84, "high"),
        (180, 120, "high"),
        (181, 100, "urgent"),
        (150, 121, "urgent"),
    ],
)
def test_blood_pressure_levels(systolic, diastolic, level):
    reading = Reading(kind=CheckKind.BLOOD_PRESSURE, systolic=systolic, diastolic=diastolic)
    assert advise(reading, PatientProfile()).level == level


@pytest.mark.parametrize(
    ("sugar", "moment", "level"),
    [
        (69, "before_food", "low"),
        (70, "before_food", "ok"),
        (130, "before_food", "ok"),
        (131, "before_food", "high"),
        (179, "after_food", "ok"),
        (180, "after_food", "high"),
    ],
)
def test_sugar_levels(sugar, moment, level):
    reading = Reading(
        kind=CheckKind.BLOOD_SUGAR, sugar_mg_dl=sugar, sugar_moment=SugarMoment(moment)
    )
    assert advise(reading, PatientProfile()).level == level


async def test_a_doctors_limit_comes_first_and_only_a_doctor_sets_it(sign_up):
    patient, staff, doctor = await sign_up(), await sign_up("staff"), await sign_up("doctor")
    await join(patient, staff, "staff")
    await join(patient, doctor, "doctor")
    limits = {"systolic_limit": 150, "diastolic_limit": 95}
    path = f"/patients/{patient.id}/limits"
    await staff.call("PUT", path, 403, json=limits)
    await patient.call("PUT", "/patients/me/limits", 403, json=limits)
    await doctor.call("PUT", path, json=limits)
    body = {"kind": "blood_pressure", "systolic": 145, "diastolic": 90}
    saved = await patient.call("POST", "/patients/me/readings", 201, json=body)
    assert saved["advice"]["title"] == "Within your doctor's limit"


async def test_dangerous_reading_tells_doctor_and_family(sign_up):
    patient, family, doctor = await sign_up(), await sign_up("family"), await sign_up("doctor")
    await join(patient, family, "family")
    await join(patient, doctor, "doctor")
    body = {"kind": "blood_sugar", "sugar_mg_dl": 58}
    saved = await family.call("POST", f"/patients/{patient.id}/readings", 201, json=body)
    assert "15 minutes" in saved["advice"]["action"]
    assert (await doctor.call("GET", "/notifications"))[0]["title"] == "Please call today"
    assert await family.call("GET", "/notifications") == []
    card = (await doctor.call("GET", "/care/patients"))[0]
    assert "Low sugar: 58" in card["needs_attention"]


async def test_mixed_up_numbers_are_refused(sign_up):
    patient = await sign_up()
    for body in (
        {"kind": "blood_pressure", "systolic": 80, "diastolic": 120},
        {"kind": "blood_pressure", "systolic": 120},
        {"kind": "blood_sugar", "systolic": 120, "diastolic": 80},
        {"kind": "dressing"},
    ):
        await patient.call("POST", "/patients/me/readings", 422, json=body)


async def test_dressing_schedule_and_infection_signs(sign_up, monkeypatch):
    patient, staff, doctor = await sign_up(), await sign_up("staff"), await sign_up("doctor")
    await join(patient, staff, "staff")
    await join(patient, doctor, "doctor")
    task = await staff.call(
        "POST",
        f"/patients/{patient.id}/care-tasks",
        201,
        json={"kind": "dressing", "title": "Left shin", "every_days": 2},
    )
    assert task["is_due"] is True

    noon = schedule.local_now().replace(hour=12, minute=0)
    monkeypatch.setattr(schedule, "local_now", lambda: noon)
    await send_reminders()
    await send_reminders()
    assert [m["title"] for m in await patient.call("GET", "/notifications")] == ["Due today"]

    response = await patient.client.post(
        "/api/v1/patients/me/dressings",
        data={"task_id": task["id"], "pain": 6, "signs": "pus,smell"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["advice"]["title"] == "Call your clinic today"
    assert (await doctor.call("GET", "/notifications"))[0]["title"] == "Please call today"

    checks = await patient.call("GET", "/patients/me/home-checks")
    assert checks["tasks"][0]["is_due"] is False
    assert checks["dressings"][0]["signs"] == ["Pus or cloudy liquid", "Bad smell"]


def test_insight_compares_two_weeks():
    now = utc_now()
    readings = [
        Reading(
            kind=CheckKind.BLOOD_PRESSURE,
            systolic=systolic,
            diastolic=80,
            measured_at=now - timedelta(days=days),
        )
        for days, systolic in ((1, 146), (3, 144), (9, 132), (12, 134))
    ]
    (insight,) = find_insights(readings, now)
    assert "133 to 145" in insight.noticed
    assert "Do not change a medicine" in insight.suggestion
    assert find_insights(readings[:2], now) == []
