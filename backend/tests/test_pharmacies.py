from datetime import time, timedelta

from app.db import get_session_factory
from app.models import Pharmacy, PharmacyStock, utc_now
from app.schemas import StockLine
from app.services import queue, stock
from app.services.pharmacies import is_open_at
from app.worker import HANDLERS

HOME = {"latitude": 28.6139, "longitude": 77.2090}
KM_IN_DEGREES = 0.009


async def add_pharmacy(name, km_north, lines, **extra):
    async with get_session_factory()() as db:
        pharmacy = Pharmacy(
            name=name, address="1 Road", phone="1234567", pin_code="110001",
            latitude=HOME["latitude"] + km_north * KM_IN_DEGREES, longitude=HOME["longitude"],
            opens_at=time(0), closes_at=time(0), **extra,
        )  # fmt: skip
        db.add(pharmacy)
        await db.commit()
        await stock.save_lines(
            db,
            pharmacy.id,
            [StockLine(name=n, strength=s, quantity=q, price_rupees=p) for n, s, q, p in lines],
        )
        return pharmacy.id


async def patient_with_medicines(sign_up):
    patient = await sign_up()
    await patient.call("PATCH", "/patients/me/profile", json=HOME)
    for name, strength in (("Metformin", "500 mg"), ("Amlodipine", "5 mg")):
        body = {"name": name, "strength": strength, "morning": 1}
        await patient.call("POST", "/medicines", 201, json=body)
    return patient


async def remove_all_pharmacies():
    from sqlalchemy import delete

    async with get_session_factory()() as db:
        await db.execute(delete(Pharmacy))
        await db.commit()


async def test_one_trip_beats_a_shorter_walk_and_other_brands_count(sign_up):
    await remove_all_pharmacies()
    await add_pharmacy("Near, one only", 0.5, [("Metformin", "500 mg", 100, 2)])
    await add_pharmacy(
        "Has both", 2, [("Glycomet", "500MG", 60, 2.5), ("Amlodipine", "5 mg", 60, 3)]
    )
    await add_pharmacy("Wrong strength", 0.2, [("Metformin", "850 mg", 100, 2)])
    await add_pharmacy("Demo shop", 0.1, [("Metformin", "500 mg", 99, 1)], is_demo=True)
    await add_pharmacy("Too few", 1, [("Metformin", "500 mg", 5, 2), ("Amlodipine", "5 mg", 60, 3)])
    patient = await patient_with_medicines(sign_up)

    found = await patient.call("POST", "/pharmacies/search", json={"days": 30})
    assert [p["name"] for p in found["pharmacies"]] == ["Has both", "Near, one only", "Too few"]
    best = found["pharmacies"][0]
    assert best["has_everything"] is True
    assert best["is_open_now"] is True
    assert 1900 < best["distance_metres"] < 2100
    assert best["total_paise"] == 30 * 250 + 30 * 300
    assert best["items"][0]["found"] == "Glycomet 500MG"
    assert best["items"][0]["is_same_brand"] is False
    assert found["pharmacies"][2]["items"][0]["status"] == "few_left"


async def test_search_goes_further_only_when_needed_and_ignores_old_stock(sign_up):
    from sqlalchemy import update

    await remove_all_pharmacies()
    both = [("Metformin", "500 mg", 100, 2), ("Amlodipine", "5 mg", 100, 2)]
    old = await add_pharmacy("Old numbers", 1, both)
    await add_pharmacy("Eight km", 8, both)
    async with get_session_factory()() as db:
        await db.execute(
            update(PharmacyStock)
            .where(PharmacyStock.pharmacy_id == old)
            .values(updated_at=utc_now() - timedelta(hours=25))
        )
        await db.commit()
    patient = await patient_with_medicines(sign_up)
    found = await patient.call("POST", "/pharmacies/search", json={})
    assert found["searched_km"] == 10
    assert [p["name"] for p in found["pharmacies"]] == ["Eight km"]


async def test_home_is_needed_and_can_come_from_a_pin_code(sign_up):
    await remove_all_pharmacies()
    await add_pharmacy("Shop", 0, [("Metformin", "500 mg", 10, 2)])
    patient = await sign_up()
    await patient.call("POST", "/medicines", 201, json={"name": "Metformin", "morning": 1})
    await patient.call("POST", "/pharmacies/search", 409, json={})
    area = await patient.call("GET", "/pharmacies/areas/110001")
    assert round(area["latitude"], 3) == round(HOME["latitude"], 3)
    await patient.call("GET", "/pharmacies/areas/999999", 404)


async def test_ask_ready_collect_fills_the_strip(sign_up):
    await remove_all_pharmacies()
    pharmacist, patient = await sign_up("pharmacist"), await patient_with_medicines(sign_up)
    shop = {
        "name": "My Shop", "address": "2 Road", "phone": "1234567", "pin_code": "110001",
        "opens_at": "09:00", "closes_at": "22:00", **HOME,
    }  # fmt: skip
    pharmacy = await pharmacist.call("PUT", "/pharmacy-desk/pharmacy", json=shop)
    medicine = (await patient.call("GET", "/medicines"))[0]
    order = await patient.call(
        "POST",
        f"/pharmacies/{pharmacy['id']}/orders",
        201,
        json={"medicine_ids": [medicine["id"]], "days": 10},
    )
    await patient.call("POST", f"/pharmacies/orders/{order['id']}/collected", 409)

    (seen,) = await pharmacist.call("GET", "/pharmacy-desk/orders")
    assert seen["lines"][0]["tablets"] == 10
    other = await sign_up("pharmacist")
    await other.call("PUT", "/pharmacy-desk/pharmacy", json=shop)
    path = f"/pharmacy-desk/orders/{order['id']}"
    await other.call("PATCH", path, 404, json={"status": "ready"})
    await pharmacist.call("PATCH", path, 204, json={"status": "ready"})
    await pharmacist.call("PATCH", path, 409, json={"status": "not_available"})

    for expected in (204, 409):
        await patient.call("POST", f"/pharmacies/orders/{order['id']}/collected", expected)
    assert (await patient.call("GET", "/medicines"))[0]["stock"] == 10


async def test_stock_file_and_key(sign_up, new_client, tmp_path, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path))
    pharmacist = await sign_up("pharmacist")
    await pharmacist.call("GET", "/pharmacy-desk/stock", 404)
    shop = {"name": "S", "address": "2 Road", "phone": "1234567", "pin_code": "110001", **HOME}
    await pharmacist.call("PUT", "/pharmacy-desk/pharmacy", json=shop)

    async def send(text: str) -> dict:
        response = await pharmacist.client.post(
            "/api/v1/pharmacy-desk/stock/file", files={"file": ("stock.csv", text.encode())}
        )
        assert response.status_code == 202, response.text
        await queue.run_next_job(HANDLERS, wait_seconds=1)
        return (await pharmacist.call("GET", "/pharmacy-desk/stock/imports"))[0]

    first = await send(
        "Name,Strength,Quantity,Price\nDolo,650 mg,50,2\nBad,1 mg,many,2\nOmez,20 mg,9,5\n"
    )
    assert (first["status"], first["rows_saved"], first["rows_skipped"]) == ("done", 2, 1)
    await send("name,strength,quantity,price\nDolo,650 mg,40,2\n")
    shelf = await pharmacist.call("GET", "/pharmacy-desk/stock")
    assert {item["name"]: item["quantity"] for item in shelf} == {"Dolo": 40, "Omez": 0}
    broken = await send("medicine,count\nDolo,1\n")
    assert broken["status"] == "failed"
    assert "columns" in broken["problem"]

    key = (await pharmacist.call("POST", "/pharmacy-desk/api-key", 201))["api_key"]
    software = new_client()
    push = {"lines": [{"name": "Dolo", "strength": "650 mg", "quantity": 7, "price_rupees": 2}]}
    path = "/api/v1/pharmacy-desk/stock/push"
    assert (await software.post(path, json=push)).status_code == 422
    assert (
        await software.post(path, json=push, headers={"X-Pharmacy-Key": "no"})
    ).status_code == 401
    good = await software.post(path, json=push, headers={"X-Pharmacy-Key": key})
    assert good.status_code == 204
    shelf = await pharmacist.call("GET", "/pharmacy-desk/stock?search=dol")
    assert shelf[0]["quantity"] == 7


async def test_one_refill_message_before_the_strip_is_empty(sign_up, monkeypatch):
    from app.services import schedule
    from app.services.reminders import send_reminders

    patient = await sign_up()
    body = {"name": "Metformin", "morning": 1, "night": 1, "stock": 5}
    await patient.call("POST", "/medicines", 201, json=body)
    quiet_hour = schedule.local_now().replace(hour=16, minute=0)
    monkeypatch.setattr(schedule, "local_now", lambda: quiet_hour)
    await send_reminders()
    await send_reminders()
    assert [m["title"] for m in await patient.call("GET", "/notifications")] == ["Buy soon"]


def test_opening_hours():
    assert is_open_at(time(9), time(22), time(21, 59))
    assert not is_open_at(time(9), time(22), time(22))
    assert is_open_at(time(20), time(2), time(1))
    assert is_open_at(time(0), time(0), time(4))


async def test_demo_doors_all_open(new_client):
    for role, path in (
        ("patient", "/pharmacies/search"),
        ("staff", "/care/patients"),
        ("doctor", "/care/patients"),
        ("pharmacist", "/pharmacy-desk/orders"),
    ):
        client = new_client()
        session = (await client.post("/api/v1/auth/demo", json={"role": role})).json()["data"]
        client.headers["Authorization"] = f"Bearer {session['access_token']}"
        method = "POST" if role == "patient" else "GET"
        response = await client.request(
            method, f"/api/v1{path}", json={} if role == "patient" else None
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["pharmacies"] if role == "patient" else data
