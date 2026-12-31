import json
from datetime import timedelta

from app.config import get_settings
from app.services import demo, schedule
from app.services.reminders import send_reminders


async def link_family(patient, family):
    invite = await patient.call("POST", "/care/invites", 201, json={"role": "family"})
    await family.call("POST", "/care/invites/accept", json={"code": invite["code"]})


async def test_remind_repeat_then_tell_family(sign_up, monkeypatch):
    patient, family = await sign_up(name="Ramesh"), await sign_up("family")
    await link_family(patient, family)
    for name in ("Metformin", "Amlodipine"):
        await patient.call("POST", "/medicines", 201, json={"name": name, "morning": 1})
    start = schedule.local_now().replace(hour=8, minute=1, second=0, microsecond=0)

    async def run_at(minutes: int) -> tuple[int, int]:
        monkeypatch.setattr(schedule, "local_now", lambda: start + timedelta(minutes=minutes))
        await send_reminders()
        return tuple(
            [len(await person.call("GET", "/notifications")) for person in (patient, family)]
        )

    assert await run_at(-5) == (0, 0)
    assert await run_at(0) == (1, 0)
    assert await run_at(5) == (1, 0)
    assert await run_at(16) == (2, 0)

    medicines = await patient.call("GET", "/medicines")
    taken = next(m for m in medicines if m["name"] == "Metformin")
    path = f"/doses/{taken['id']}/{start.date()}/morning"
    await patient.call("PUT", path, json={"status": "taken"})

    assert await run_at(32) == (2, 1)
    message = (await family.call("GET", "/notifications"))[0]
    assert "Amlodipine" in message["body"]
    assert "Metformin" not in message["body"]
    assert "may have been taken" in message["body"]
    assert await run_at(60) == (2, 1)


async def test_only_the_timer_can_start_reminders(new_client):
    client = new_client()
    path = "/api/v1/internal/reminders"
    assert (await client.post(path)).status_code == 403
    headers = {"X-Cron-Secret": "test-cron-secret-test-cron-secret-1"}
    assert (await client.post(path, headers=headers)).status_code == 202


async def demo_patient(new_client):
    client = new_client()
    session = (await client.post("/api/v1/auth/demo", json={"role": "patient"})).json()["data"]
    client.headers["Authorization"] = f"Bearer {session['access_token']}"
    return client


async def test_old_demo_people_are_deleted(new_client, monkeypatch):
    client = await demo_patient(new_client)
    await send_reminders()
    assert (await client.get("/api/v1/auth/me")).status_code == 200
    monkeypatch.setattr(demo, "KEEP_DEMO_FOR", timedelta(0))
    await send_reminders()
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_the_daily_gemini_limit_falls_back_to_the_rule(new_client, fake_gemini, monkeypatch):
    monkeypatch.setattr(get_settings(), "gemini_calls_per_day", 0)
    client = await demo_patient(new_client)
    answer = (await client.get("/api/v1/doses/prediction")).json()["data"]
    assert answer["made_by"] == "simple_rule"


async def test_rule_predicts_nights_when_gemini_is_off(new_client):
    client = await demo_patient(new_client)
    data = (await client.get("/api/v1/doses/prediction")).json()["data"]
    risks = {item["slot"]: item["risk"] for item in data["predictions"]}
    assert data["made_by"] == "simple_rule"
    assert risks["night"] == "high"
    assert risks["morning"] == "low"


async def test_gemini_sees_only_counts_and_is_asked_once(new_client, fake_gemini):
    client = await demo_patient(new_client)
    words = {"noticed": "Nights slip", "why_it_matters": "Routine", "suggestion": "Use a glass"}
    predictions = [
        {"slot": "morning", "risk": "low", **words},
        {"slot": "night", "risk": "high", **words},
    ]
    fake_gemini.replies.append(json.dumps({"predictions": predictions}))
    for _ in range(2):
        data = (await client.get("/api/v1/doses/prediction")).json()["data"]
        assert data["made_by"] == "gemini"
    assert len(fake_gemini.prompts) == 1
    prompt = fake_gemini.prompts[0]
    assert not any(word in prompt for word in ("Ramesh", "Metformin", "Pneumonia", "demo-"))


async def test_an_incomplete_gemini_answer_is_not_shown(new_client, fake_gemini):
    client = await demo_patient(new_client)
    fake_gemini.replies.append(json.dumps({"predictions": []}))
    data = (await client.get("/api/v1/doses/prediction")).json()["data"]
    assert data["made_by"] == "simple_rule"


async def test_a_stopped_medicine_is_not_repeated(sign_up, monkeypatch):
    patient, family = await sign_up(), await sign_up("family")
    await link_family(patient, family)
    await patient.call("POST", "/medicines", 201, json={"name": "Metformin", "morning": 1})
    start = schedule.local_now().replace(hour=8, minute=1, second=0, microsecond=0)
    monkeypatch.setattr(schedule, "local_now", lambda: start)
    await send_reminders()
    medicine = (await patient.call("GET", "/medicines"))[0]
    await patient.call("DELETE", f"/medicines/{medicine['id']}", 204)
    for minutes in (16, 32, 180):
        monkeypatch.setattr(
            schedule, "local_now", lambda minutes=minutes: start + timedelta(minutes=minutes)
        )
        await send_reminders()
    assert len(await patient.call("GET", "/notifications")) == 1
    assert await family.call("GET", "/notifications") == []
    assert (await patient.call("GET", "/patients/me/summary"))["medicines"] == []
