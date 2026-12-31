import asyncio
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

from sqlalchemy import update

from app.db import get_session_factory
from app.models import FoodTiming, Medicine, Slot, utc_now
from app.services import passport, schedule

MEALS = schedule.MealTimes(time(8), time(13), time(21))

METFORMIN = {"name": "Glycomet 500 SR", "strength": "500 mg", "morning": 1, "night": 1, "stock": 6}


def set_time(monkeypatch, hour: int, minute: int = 0) -> datetime:
    now = schedule.local_now().replace(hour=hour, minute=minute, second=0, microsecond=0)
    monkeypatch.setattr(schedule, "local_now", lambda: now)
    return now


def test_stopped_medicine_until_uses_local_date():
    medicine = Medicine(
        id=uuid4(),
        name="Metformin",
        strength="500 mg",
        morning=1,
        noon=0,
        night=0,
        food_timing=FoodTiming.ANY_TIME,
        starts_on=date(2026, 12, 1),
        stopped_at=datetime(2026, 12, 31, 18, 30, tzinfo=UTC),
    )

    row = passport.to_passport_medicine(medicine, None, Counter(), False)

    assert row.until == date(2027, 1, 1)


async def test_brand_name_is_recognised_and_stock_is_explained(sign_up):
    person = await sign_up()
    medicine = await person.call("POST", "/medicines", 201, json=METFORMIN)
    assert medicine["catalog_key"] == "metformin"
    assert medicine["used_for"] == "Type 2 diabetes"
    assert medicine["days_left"] == 3


async def test_doses_from_before_the_medicine_was_added_do_not_count():
    now = schedule.local_now()
    medicine = Medicine(
        food_timing=FoodTiming.ANY_TIME,
        morning=1,
        noon=0,
        night=1,
        starts_on=now.date(),
        ends_on=None,
        created_at=now,
    )
    late_evening = now.replace(hour=23, minute=30)
    medicine.created_at = now.replace(hour=15)
    statuses = [
        schedule.dose_status(None, medicine, now.date(), slot, late_evening, MEALS)
        for slot in (Slot.MORNING, Slot.NIGHT)
    ]
    assert statuses == ["none", "no_answer"]


async def test_day_shows_due_upcoming_and_no_answer(sign_up, monkeypatch):
    person = await sign_up()
    await person.call("POST", "/medicines", 201, json=METFORMIN)
    async with get_session_factory()() as db:
        await db.execute(update(Medicine).values(created_at=utc_now() - timedelta(days=1)))
        await db.commit()
    set_time(monkeypatch, 8, 30)
    assert [d["status"] for d in (await person.call("GET", "/doses"))["doses"]] == [
        "due",
        "upcoming",
    ]
    set_time(monkeypatch, 21, 10)
    assert [d["status"] for d in (await person.call("GET", "/doses"))["doses"]] == [
        "no_answer",
        "due",
    ]


async def test_taps_at_the_same_moment_take_one_tablet(sign_up):
    person = await sign_up()
    medicine = await person.call("POST", "/medicines", 201, json=METFORMIN)
    today = schedule.local_now().date()
    path = f"/doses/{medicine['id']}/{today}/morning"
    await asyncio.gather(*(person.call("PUT", path, json={"status": "taken"}) for _ in range(8)))
    assert (await person.call("GET", "/medicines"))[0]["stock"] == 5

    await person.call("PUT", path, json={"status": "skipped"})
    assert (await person.call("GET", "/medicines"))[0]["stock"] == 6
    await person.call("PUT", path, json={"status": "taken"})
    await person.call("DELETE", path)
    assert (await person.call("GET", "/medicines"))[0]["stock"] == 6


async def test_only_planned_doses_up_to_today_can_be_marked(sign_up):
    person = await sign_up()
    medicine = await person.call("POST", "/medicines", 201, json=METFORMIN)
    today = schedule.local_now().date()
    taken = {"status": "taken"}
    base = f"/doses/{medicine['id']}"
    await person.call("PUT", f"{base}/{today}/noon", 404, json=taken)
    await person.call("PUT", f"{base}/{today + timedelta(days=1)}/morning", 409, json=taken)
    await person.call("PUT", f"{base}/{today}/morning", 422, json={"status": "no_answer"})


async def test_other_people_cannot_touch_my_medicine(sign_up):
    owner, stranger = await sign_up(), await sign_up()
    medicine = await owner.call("POST", "/medicines", 201, json=METFORMIN)
    today = schedule.local_now().date()
    path = f"/doses/{medicine['id']}/{today}/morning"
    await stranger.call("PUT", path, 404, json={"status": "taken"})
    await stranger.call("DELETE", f"/medicines/{medicine['id']}", 404)
    assert await stranger.call("GET", "/medicines") == []


async def test_bad_numbers_are_refused(sign_up):
    person = await sign_up()
    for change in ({"morning": -1}, {"night": 99}, {"stock": -5}, {"name": "  "}):
        await person.call("POST", "/medicines", 422, json={**METFORMIN, **change})


async def test_doses_follow_meal_times_and_food(sign_up):
    person = await sign_up()
    await person.call(
        "PATCH", "/patients/me/profile", json={"breakfast_at": "09:00", "dinner_at": "20:00"}
    )
    for name, timing in (("Omez", "before_food"), ("Metformin", "after_food")):
        body = {"name": name, "morning": 1, "night": 1, "food_timing": timing}
        await person.call("POST", "/medicines", 201, json=body)
    times = {m["name"]: m["times"] for m in await person.call("GET", "/medicines")}
    assert times == {
        "Omez": ["08:30:00", "19:30:00"],
        "Metformin": ["09:30:00", "20:30:00"],
    }


async def test_a_stopped_medicine_keeps_its_history(new_client):
    client = new_client()
    session = (await client.post("/api/v1/auth/demo", json={"role": "patient"})).json()["data"]
    client.headers["Authorization"] = f"Bearer {session['access_token']}"

    async def in_summary() -> dict:
        summary = (await client.get("/api/v1/patients/me/summary")).json()["data"]
        return next(m for m in summary["medicines"] if m["name"] == "Metformin")

    before = await in_summary()
    medicine_id = before["medicine_id"]
    assert (await client.delete(f"/api/v1/medicines/{medicine_id}")).status_code == 204
    after = await in_summary()
    assert before["is_running"] and not after["is_running"]
    assert after["taken"] == before["taken"] > 0
    assert after["skipped"] == before["skipped"]

    passport = (await client.get("/api/v1/patients/me/passport")).json()["data"]
    row = next(m for m in passport["medicines"] if m["id"] == medicine_id)
    assert row["doses_taken"] == after["taken"]
    assert row["until"] == schedule.local_now().date().isoformat()


def test_doses_after_a_stop_are_not_missed():
    now = schedule.local_now().replace(hour=23)
    medicine = Medicine(
        name="A", morning=1, night=1, starts_on=now.date(), food_timing=FoodTiming.ANY_TIME
    )
    medicine.created_at = now - timedelta(days=3)
    medicine.stopped_at = now.replace(hour=12)
    morning, night = (
        schedule.dose_status(None, medicine, now.date(), slot, now, MEALS)
        for slot in (Slot.MORNING, Slot.NIGHT)
    )
    assert (morning, night) == ("no_answer", "none")
