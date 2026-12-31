from datetime import datetime, time, timedelta

from app.config import get_settings
from app.services import schedule
from app.services.reminders import send_reminders


def at(day_offset: int, hour: int) -> datetime:
    day = datetime.now(get_settings().timezone).date()
    return datetime.combine(
        day + timedelta(days=day_offset), time(hour), tzinfo=get_settings().timezone
    )


async def add_visit(person, starts_at: datetime) -> dict:
    body = {"title": "Blood test", "place": "City lab", "starts_at": starts_at.isoformat()}
    return await person.call("POST", "/visits", 201, json=body)


def round_at(monkeypatch):
    async def run(moment: datetime) -> None:
        monkeypatch.setattr(schedule, "local_now", lambda: moment)
        await send_reminders()

    return run


async def titles(person) -> list[str]:
    return [message["title"] for message in await person.call("GET", "/notifications")]


async def test_reminders_before_the_visit_then_did_you_go_then_family(sign_up, monkeypatch):
    patient, family = await sign_up(name="Ramesh"), await sign_up("family")
    invite = await patient.call("POST", "/care/invites", 201, json={"role": "family"})
    await family.call("POST", "/care/invites/accept", json={"code": invite["code"]})
    visit = await add_visit(patient, at(5, 11))
    assert [datetime.fromisoformat(moment) for moment in visit["next_reminders"]] == [
        at(2, 8), at(4, 21), at(5, 8),
    ]  # fmt: skip

    run = round_at(monkeypatch)
    expected = [
        (at(2, 8), "Blood test in 3 days"),
        (at(4, 21), "Blood test tomorrow"),
        (at(5, 8), "Blood test today"),
        (at(6, 8), "Did you go? Blood test"),
    ]
    for count, (moment, title) in enumerate(expected, start=1):
        await run(moment)
        await run(moment + timedelta(minutes=5))
        found = await titles(patient)
        assert len(found) == count
        assert found[0] == title
    assert await titles(family) == []

    await run(at(7, 8))
    assert await titles(family) == ["Appointment not confirmed"]
    assert len(await titles(patient)) == 4


async def test_saying_i_went_stops_the_follow_up(sign_up, monkeypatch):
    patient = await sign_up()
    visit = await add_visit(patient, at(1, 11))
    await patient.call("PATCH", f"/visits/{visit['id']}", json={"is_done": True})
    await round_at(monkeypatch)(at(2, 8))
    assert await titles(patient) == []


async def test_late_rounds_send_one_reminder_and_never_a_stale_one(sign_up, monkeypatch):
    patient = await sign_up()
    await add_visit(patient, at(4, 11))
    run = round_at(monkeypatch)
    await run(at(3, 22))
    assert await titles(patient) == ["Blood test tomorrow"]
    await run(at(4, 13))
    assert await titles(patient) == ["Blood test tomorrow"]


async def test_a_missed_visit_can_move_to_a_new_day(sign_up, monkeypatch):
    patient = await sign_up()
    visit = await add_visit(patient, at(-1, 11))
    assert visit["is_unconfirmed"] is True
    assert visit["next_reminders"] == []
    moved = await patient.call(
        "PATCH", f"/visits/{visit['id']}", json={"starts_at": at(6, 9).isoformat()}
    )
    assert moved["is_unconfirmed"] is False
    assert len(moved["next_reminders"]) == 3
    await round_at(monkeypatch)(at(3, 8))
    assert await titles(patient) == ["Blood test in 3 days"]


async def test_only_the_owner_can_remove_a_visit(sign_up):
    patient, stranger = await sign_up(), await sign_up()
    visit = await add_visit(patient, at(3, 11))
    await stranger.call("DELETE", f"/visits/{visit['id']}", 404)
    await patient.call("DELETE", f"/visits/{visit['id']}", 204)
    assert await patient.call("GET", "/visits") == []


async def test_the_doctor_sees_an_unconfirmed_visit(sign_up):
    patient, doctor = await sign_up(), await sign_up("doctor")
    invite = await patient.call("POST", "/care/invites", 201, json={"role": "doctor"})
    await doctor.call("POST", "/care/invites/accept", json={"code": invite["code"]})
    await add_visit(patient, at(-1, 11))
    card = (await doctor.call("GET", "/care/patients"))[0]
    assert "Blood test: not confirmed" in card["needs_attention"]
    assert card["next_visit"] is None
