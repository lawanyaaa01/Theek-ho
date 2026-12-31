import pytest

from app.models import Role
from app.permissions import ROLE_PERMISSIONS, Permission


async def test_every_role_has_only_known_permissions():
    assert set(ROLE_PERMISSIONS) == set(Role)
    assert Permission.DECIDE_SERIOUS_CAUTION not in ROLE_PERMISSIONS[Role.STAFF]
    assert Permission.VIEW_PATIENT not in ROLE_PERMISSIONS[Role.ADMIN]
    assert Permission.VIEW_PATIENT not in ROLE_PERMISSIONS[Role.PHARMACIST]


async def test_professionals_wait_for_an_admin(sign_up):
    doctor = await sign_up("doctor", approved=False)
    await doctor.call("GET", "/care/patients", 403)
    assert (await doctor.call("GET", "/auth/me"))["is_approved"] is False

    patient = await sign_up()
    await patient.call("GET", "/admin/accounts", 403)
    await patient.call("POST", f"/admin/accounts/{doctor.id}/approve", 403)

    admin = await sign_up_admin(sign_up)
    waiting = {account["id"] for account in await admin.call("GET", "/admin/accounts")}
    assert doctor.id in waiting
    await admin.call("POST", f"/admin/accounts/{doctor.id}/approve", 204)
    await doctor.call("GET", "/care/patients")


async def sign_up_admin(sign_up):
    from sqlalchemy import update

    from app.db import get_engine
    from app.models import User

    admin = await sign_up()
    async with get_engine().begin() as connection:
        await connection.execute(update(User).where(User.id == admin.id).values(role=Role.ADMIN))
    return admin


async def test_nobody_can_register_as_admin(new_client):
    body = {
        "email": "boss@example.com",
        "password": "a-long-password",
        "full_name": "Boss",
        "role": "admin",
    }
    assert (await new_client().post("/api/v1/auth/register", json=body)).status_code == 422


@pytest.mark.parametrize("role", ["staff", "doctor", "pharmacist"])
async def test_professionals_must_say_where_they_work(new_client, role):
    body = {
        "email": f"{role}@example.com",
        "password": "a-long-password",
        "full_name": "Someone",
        "role": role,
    }
    assert (await new_client().post("/api/v1/auth/register", json=body)).status_code == 422


async def test_staff_register_a_patient_who_takes_over_later(sign_up, new_client):
    staff = await sign_up("staff")
    slip = await staff.call("POST", "/care/patients", 201, json={"full_name": "Kamala Devi"})
    await staff.call(
        "PATCH", f"/patients/{slip['patient_id']}/profile", json={"allergies": ["Penicillin"]}
    )

    kamala = await sign_up(name="Kamala Devi", claim_code=slip["claim_code"])
    assert kamala.id == slip["patient_id"]
    profile = await kamala.call("GET", "/patients/me/profile")
    assert profile["allergies"] == ["Penicillin"]

    again = {
        "email": "thief@example.com",
        "password": "a-long-password",
        "full_name": "Thief",
        "claim_code": slip["claim_code"],
    }
    assert (await new_client().post("/api/v1/auth/register", json=again)).status_code == 404


async def test_access_ends_by_itself(sign_up):
    from sqlalchemy import text

    from app.db import get_engine

    patient, doctor = await sign_up(), await sign_up("doctor")
    invite = await patient.call(
        "POST", "/care/invites", 201, json={"role": "doctor", "access_days": 1}
    )
    await doctor.call("POST", "/care/invites/accept", json={"code": invite["code"]})
    await doctor.call("GET", f"/patients/{patient.id}/passport")
    async with get_engine().begin() as connection:
        await connection.execute(
            text("UPDATE care_links SET expires_at = now() WHERE carer_id = :id"),
            {"id": doctor.id},
        )
    await doctor.call("GET", f"/patients/{patient.id}/passport", 404)
    assert await doctor.call("GET", "/care/patients") == []
    assert await patient.call("GET", "/care/links") == []


async def test_a_patient_cannot_open_another_patient(sign_up):
    first, second = await sign_up(), await sign_up()
    for path in ("profile", "passport", "summary", "home-checks", "meals", "papers/latest"):
        await first.call("GET", f"/patients/{second.id}/{path}", 404)
        await first.call("GET", f"/patients/me/{path}")
    await first.call("GET", "/patients/not-an-id/passport", 404)
