from app.services.safety_check import amount_a_day

PNG = b"\x89PNG\r\n\x1a\n made-up picture"


async def join(patient, helper, role):
    invite = await patient.call("POST", "/care/invites", 201, json={"role": role})
    await helper.call("POST", "/care/invites/accept", json={"code": invite["code"]})


def test_daily_amount_is_only_added_up_when_it_is_simple():
    assert amount_a_day("500 mg", 2) == "1000 mg"
    assert amount_a_day("0.5mg", 1) == "0.5 mg"
    assert amount_a_day("5/325 mg", 2) == ""
    assert amount_a_day("500 mg", 0) == ""


async def test_records_travel_with_the_patient_and_views_are_written_down(
    sign_up, tmp_path, monkeypatch
):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path))
    patient, staff, doctor = (
        await sign_up(),
        await sign_up("staff"),
        await sign_up("doctor", "Dr. New"),
    )
    await join(patient, staff, "staff")
    response = await staff.client.post(
        f"/api/v1/patients/{patient.id}/records",
        files={"file": ("scan.png", PNG)},
        data={"title": "Chest X-ray", "kind": "scan", "taken_on": "2026-12-01"},
    )
    assert response.status_code == 201, response.text
    record = response.json()["data"]
    assert record["hospital"] == "City Hospital"

    path = f"/patients/{patient.id}/records/{record['id']}/file"
    await doctor.call("GET", path, 404)
    await join(patient, doctor, "doctor")
    file = await doctor.client.get(f"/api/v1{path}")
    assert file.content == PNG
    await doctor.call("GET", f"/patients/{patient.id}/passport")

    views = await patient.call("GET", "/care/views")
    assert [(view["name"], view["what"]) for view in views] == [
        ("Dr. New", "the health passport"),
        ("Dr. New", "the record Chest X-ray"),
    ]


async def test_export_is_a_fhir_bundle(sign_up):
    patient = await sign_up(name="Ramesh")
    await patient.call("PATCH", "/patients/me/profile", json={"allergies": ["Penicillin"]})
    body = {"name": "Metformin", "strength": "500 mg", "morning": 1, "night": 1}
    await patient.call("POST", "/medicines", 201, json=body)
    reading = {"kind": "blood_pressure", "systolic": 128, "diastolic": 79}
    await patient.call("POST", "/patients/me/readings", 201, json=reading)
    bundle = (await patient.client.get("/api/v1/patients/me/passport/fhir")).json()
    assert bundle["resourceType"] == "Bundle"
    kinds = [entry["resource"]["resourceType"] for entry in bundle["entry"]]
    assert kinds == ["Patient", "AllergyIntolerance", "MedicationStatement", "Observation"]


async def test_emergency_card_opens_without_signing_in_until_switched_off(sign_up, new_client):
    patient = await sign_up(name="Ramesh")
    profile = {"allergies": ["Penicillin"], "blood_group": "B+", "address": "12 Garden Road"}
    await patient.call("PATCH", "/patients/me/profile", json=profile)
    assert (await patient.call("GET", "/emergency-card"))["token"] is None
    token = (await patient.call("POST", "/emergency-card", 201))["token"]

    stranger = new_client()
    card = (await stranger.get(f"/api/v1/emergency-card/{token}")).json()["data"]
    assert card["blood_group"] == "B+"
    assert "Garden Road" not in str(card)
    assert (await patient.call("GET", "/care/views"))[0]["what"] == "the emergency card"

    await patient.call("DELETE", "/emergency-card", 204)
    assert (await stranger.get(f"/api/v1/emergency-card/{token}")).status_code == 404
