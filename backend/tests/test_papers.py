import json

from google.genai import errors

from app.db import get_redis
from app.services import queue
from app.worker import HANDLERS

PDF = b"%PDF-1.7 made-up paper"
READING = {
    "reason": "Pneumonia",
    "medicines": [{"name": "Metformin", "strength": "500 mg", "morning": 1, "night": 1}],
    "visits": [{"title": "Doctor visit", "on": "2027-01-05"}],
    "warning_signs": ["Trouble breathing"],
}


async def upload(person, content=PDF, name="paper.pdf"):
    return await person.client.post("/api/v1/patients/me/papers", files={"file": (name, content)})


async def test_upload_read_check_and_confirm(sign_up, fake_gemini, monkeypatch, tmp_path):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path))
    person, stranger = await sign_up(), await sign_up()
    uploaded = await upload(person)
    assert uploaded.status_code == 202
    paper = uploaded.json()["data"]
    assert paper["status"] == "reading"

    fake_gemini.replies.append(json.dumps(READING))
    assert await queue.run_next_job(HANDLERS, wait_seconds=1)
    ready = await person.call("GET", f"/patients/me/papers/{paper['id']}")
    assert ready["status"] == "ready"
    assert ready["reading"]["medicines"][0]["name"] == "Metformin"
    assert await person.call("GET", "/medicines") == []

    file = await person.client.get(f"/api/v1/patients/me/papers/{paper['id']}/file")
    assert file.content == PDF
    for path in ("", "/file"):
        await stranger.call("GET", f"/patients/me/papers/{paper['id']}{path}", 404)

    body = {
        "reason": "Pneumonia",
        "medicines": [{"name": "Metformin", "morning": 1, "night": 1}],
        "visits": [{"title": "Doctor visit", "starts_at": "2027-01-05T11:00:00+05:30"}],
        "warning_signs": ["Trouble breathing"],
    }
    await person.call("POST", f"/patients/me/papers/{paper['id']}/confirm", json=body)
    assert len(await person.call("GET", "/medicines")) == 1
    await person.call("POST", f"/patients/me/papers/{paper['id']}/confirm", 409, json=body)
    assert len(await person.call("GET", "/medicines")) == 1


async def test_busy_gemini_is_retried_and_a_dead_one_fails_kindly(sign_up, fake_gemini):
    person = await sign_up()
    busy = errors.ServerError(503, {"error": {"message": "busy"}})
    fake_gemini.replies.extend([busy, "not json", json.dumps(READING)])
    first = (await upload(person)).json()["data"]
    await queue.run_next_job(HANDLERS, wait_seconds=1)
    assert (await person.call("GET", f"/patients/me/papers/{first['id']}"))["status"] == "ready"

    fake_gemini.replies.append(errors.ClientError(400, {"error": {"message": "bad key"}}))
    second = (await upload(person)).json()["data"]
    await queue.run_next_job(HANDLERS, wait_seconds=1)
    failed = await person.call("GET", f"/patients/me/papers/{second['id']}")
    assert failed["status"] == "failed"
    assert "type the medicines" in failed["problem"]


async def test_wrong_empty_and_huge_files_are_refused(sign_up):
    person = await sign_up()
    for content in (b"", b"MZ program", b"%PDF-" + b"0" * (4 * 1024 * 1024 + 1)):
        response = await upload(person, content)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "file_rejected"


async def test_sample_paper_marks_the_unclear_line(sign_up):
    person = await sign_up()
    paper = await person.call("POST", "/patients/me/papers/sample", 201)
    unclear = [m["name"] for m in paper["reading"]["medicines"] if m["unclear"]]
    assert unclear == ["Paracetamol"]


async def test_a_failing_job_is_tried_three_times_then_kept():
    async def always_fails(_payload):
        raise RuntimeError("no")

    await queue.add_job("broken")
    for _ in range(3):
        assert await queue.run_next_job({"broken": always_fails}, wait_seconds=1)
    redis = get_redis()
    assert await redis.llen(queue.FAILED) == 1
    assert await redis.llen(queue.WAITING) == await redis.llen(queue.WORKING) == 0


async def test_jobs_left_by_a_crash_come_back():
    await queue.add_job("later")
    redis = get_redis()
    await redis.lmove(queue.WAITING, queue.WORKING)
    await queue.return_unfinished_jobs()
    assert await redis.llen(queue.WAITING) == 1
