"""Hospital staff add a prescription, and cautions are found across hospitals."""


async def join(patient, helper, role):
    invite = await patient.call("POST", "/care/invites", 201, json={"role": role})
    await helper.call("POST", "/care/invites/accept", json={"code": invite["code"]})


async def new_paper(helper, patient):
    return await helper.call("POST", f"/patients/{patient.id}/papers/sample", 201)


def confirm_body(*names, **extra):
    medicines = [{"name": name, "strength": "20 mg", "morning": 1} for name in names]
    return {"hospital": "City Hospital", "doctor_name": "Dr. Rao", "medicines": medicines} | extra


async def test_staff_prescription_reaches_the_patients_day(sign_up):
    patient, staff = await sign_up(), await sign_up("staff")
    await join(patient, staff, "staff")
    paper = await new_paper(staff, patient)
    body = confirm_body("Amlodipine")
    body["medicines"][0] |= {"food_timing": "after_food", "ends_on": "2099-01-01"}
    saved = await staff.call(
        "POST", f"/patients/{patient.id}/papers/{paper['id']}/confirm", json=body
    )
    assert saved["paper"]["status"] == "confirmed"
    assert saved["paper"]["checked_by_staff"] is True

    medicine = (await patient.call("GET", "/medicines"))[0]
    assert medicine["ends_on"] == "2099-01-01"
    assert medicine["times"] == ["08:30:00"]
    assert (await patient.call("GET", "/notifications"))[0]["title"] == "Your medicines are ready"


async def test_serious_caution_waits_for_a_doctor(sign_up):
    patient, staff, doctor = await sign_up(), await sign_up("staff"), await sign_up("doctor")
    await join(patient, staff, "staff")
    await join(patient, doctor, "doctor")
    first = await new_paper(staff, patient)
    await staff.call(
        "POST",
        f"/patients/{patient.id}/papers/{first['id']}/confirm",
        json=confirm_body("Clopidogrel"),
    )

    second = await new_paper(staff, patient)
    path = f"/patients/{patient.id}/papers/{second['id']}/confirm"
    held = await staff.call("POST", path, json=confirm_body("Omez"))
    assert held["paper"]["status"] == "needs_doctor"
    assert held["flags"][0]["level"] == "serious"
    assert held["flags"][0]["prescribed_at"] == "City Hospital"
    assert len(await patient.call("GET", "/medicines")) == 1

    card = (await doctor.call("GET", "/care/patients"))[0]
    assert "Prescription waiting for a doctor" in card["needs_attention"]
    draft = await doctor.call("GET", f"/patients/{patient.id}/papers/{second['id']}")
    assert draft["reading"]["medicines"][0]["name"] == "Omez"

    await doctor.call("POST", path, 409, json=confirm_body("Omez"))
    note = "Short course, no other choice available"
    decided = await doctor.call("POST", path, json=confirm_body("Omez", decision_note=note))
    assert decided["paper"]["status"] == "confirmed"
    assert decided["paper"]["decision_note"] == note
    assert len(await patient.call("GET", "/medicines")) == 2


async def test_allergy_and_same_ingredient_are_found(sign_up):
    patient, staff = await sign_up(), await sign_up("staff")
    await join(patient, staff, "staff")
    await staff.call(
        "PATCH", f"/patients/{patient.id}/profile", json={"allergies": ["Penicillin", "Dust"]}
    )
    await patient.call("POST", "/medicines", 201, json={"name": "Glycomet", "morning": 1})
    current = (await patient.call("GET", "/medicines"))[0]

    path = f"/patients/{patient.id}/papers/check"
    names = ["Augmentin", "Metformin", "Mystery Tonic"]
    flags = await staff.call("POST", path, json={"medicines": names})
    assert [(flag["kind"], flag["level"]) for flag in flags] == [
        ("allergy", "serious"),
        ("same_ingredient", "serious"),
        ("not_in_list", "unknown"),
    ]
    flags = await staff.call(
        "POST", path, json={"medicines": ["Metformin"], "replaces": [current["id"]]}
    )
    assert flags == []


async def test_replacing_stops_the_old_medicine(sign_up):
    patient, staff = await sign_up(), await sign_up("staff")
    await join(patient, staff, "staff")
    await patient.call("POST", "/medicines", 201, json={"name": "Glycomet", "morning": 1})
    old = (await patient.call("GET", "/medicines"))[0]
    paper = await new_paper(staff, patient)
    body = confirm_body("Metformin", replaces=[old["id"]])
    await staff.call("POST", f"/patients/{patient.id}/papers/{paper['id']}/confirm", json=body)
    assert [m["name"] for m in await patient.call("GET", "/medicines")] == ["Metformin"]

    passport = await patient.call("GET", "/patients/me/passport")
    assert [(m["name"], m["is_current"]) for m in passport["medicines"]] == [
        ("Metformin", True),
        ("Glycomet", False),
    ]


async def test_family_cannot_add_prescriptions(sign_up):
    patient, family = await sign_up(), await sign_up("family")
    await join(patient, family, "family")
    await family.call("POST", f"/patients/{patient.id}/papers/sample", 403)
    await family.call("PATCH", f"/patients/{patient.id}/profile", 403, json={"diet": "vegan"})
