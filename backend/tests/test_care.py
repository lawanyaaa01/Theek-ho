async def link(patient, carer, role):
    invite = await patient.call("POST", "/care/invites", 201, json={"role": role})
    await carer.call("POST", "/care/invites/accept", json={"code": invite["code"].lower()})
    return invite


async def test_doctor_sees_a_patient_only_after_an_invite(sign_up):
    patient, doctor = await sign_up(name="Ramesh"), await sign_up("doctor", "Dr. Asha")
    summary_path = f"/patients/{patient.id}/summary"
    await doctor.call("GET", summary_path, 404)

    invite = await link(patient, doctor, "doctor")
    summary = await doctor.call("GET", summary_path)
    assert summary["patient_name"] == "Ramesh"

    second_doctor = await sign_up("doctor")
    await second_doctor.call("POST", "/care/invites/accept", 404, json={"code": invite["code"]})
    await second_doctor.call("GET", summary_path, 404)


async def test_removing_someone_ends_their_access(sign_up):
    patient, doctor = await sign_up(), await sign_up("doctor")
    await link(patient, doctor, "doctor")
    links = await patient.call("GET", "/care/links")
    await patient.call("DELETE", f"/care/links/{links[0]['id']}", 204)
    await doctor.call("GET", f"/patients/{patient.id}/summary", 404)


async def test_each_role_can_do_only_its_own_things(sign_up):
    patient, family = await sign_up(), await sign_up("family")
    await link(patient, family, "family")
    note = {"body": "Rest well"}
    await family.call("GET", f"/patients/{patient.id}/summary")
    await family.call("POST", f"/patients/{patient.id}/notes", 403, json=note)
    await family.call("GET", "/medicines", 403)
    await patient.call("GET", "/care/patients", 403)


async def test_a_doctor_code_does_not_work_for_family(sign_up):
    patient, family = await sign_up(), await sign_up("family")
    invite = await patient.call("POST", "/care/invites", 201, json={"role": "doctor"})
    await family.call("POST", "/care/invites/accept", 403, json={"code": invite["code"]})


async def test_doctor_note_reaches_the_patient(sign_up):
    patient, doctor = await sign_up(), await sign_up("doctor", "Dr. Asha")
    await link(patient, doctor, "doctor")
    path = f"/patients/{patient.id}/notes"
    await doctor.call("POST", path, 201, json={"body": "Bring your strips"})
    messages = await patient.call("GET", "/notifications")
    assert messages[0]["title"] == "A note from Dr. Asha"
    assert (await patient.call("GET", "/patients/me/summary"))["notes"][0][
        "body"
    ] == "Bring your strips"


async def test_demo_shows_both_sides(new_client):
    for role, path in (("patient", "/patients/me/summary"), ("doctor", "/care/patients")):
        client = new_client()
        session = (await client.post("/api/v1/auth/demo", json={"role": role})).json()["data"]
        client.headers["Authorization"] = f"Bearer {session['access_token']}"
        response = await client.get(f"/api/v1{path}")
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        if role == "patient":
            assert data["pairs"][0]["level"] in {"ask", "mild"}
            assert len(data["grid"]) == 14
        else:
            assert [card["name"] for card in data] == ["Ramesh K.", "Sunita P."]
