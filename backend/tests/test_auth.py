from datetime import UTC, datetime, timedelta

import jwt

from app.services import accounts


async def test_sign_up_sign_in_and_me(new_client):
    client = new_client()
    body = {"email": "Asha@Example.com", "password": "a-long-password", "full_name": "Asha"}
    created = await client.post("/api/v1/auth/register", json=body)
    assert created.status_code == 201
    assert "password" not in created.text.lower()

    again = await client.post("/api/v1/auth/register", json=body)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "conflict"

    session = await client.post(
        "/api/v1/auth/login", json={"email": "asha@example.com", "password": "a-long-password"}
    )
    token = session.json()["data"]["access_token"]
    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["data"]["full_name"] == "Asha"


async def test_wrong_password_and_unknown_email_look_the_same(new_client, sign_up):
    await sign_up()
    client = new_client()
    answers = [
        await client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-one"})
        for email in ("nobody@example.com", "asha@example.com")
    ]
    assert {answer.status_code for answer in answers} == {401}
    assert len({answer.json()["error"]["message"] for answer in answers}) == 1


async def test_refresh_token_works_once_and_reuse_signs_everyone_out(sign_up, monkeypatch):
    person = await sign_up()
    first_cookie = person.client.cookies["theekho_refresh"]
    assert (await person.client.post("/api/v1/auth/refresh")).status_code == 200
    second_cookie = person.client.cookies["theekho_refresh"]
    assert second_cookie != first_cookie

    person.client.cookies.clear()
    monkeypatch.setattr(accounts, "REUSE_GRACE", timedelta(0))
    stolen = {"Cookie": f"theekho_refresh={first_cookie}"}
    assert (await person.client.post("/api/v1/auth/refresh", headers=stolen)).status_code == 401
    newest = {"Cookie": f"theekho_refresh={second_cookie}"}
    assert (await person.client.post("/api/v1/auth/refresh", headers=newest)).status_code == 401


async def test_two_tabs_refreshing_together_both_stay_signed_in(sign_up):
    person = await sign_up()
    shared = {"Cookie": f"theekho_refresh={person.client.cookies['theekho_refresh']}"}
    person.client.cookies.clear()
    for _ in range(2):
        response = await person.client.post("/api/v1/auth/refresh", headers=shared)
        assert response.status_code == 200
        person.client.cookies.clear()


async def test_a_token_stops_working_after_sign_out(sign_up):
    person = await sign_up()
    old = {"Cookie": f"theekho_refresh={person.client.cookies['theekho_refresh']}"}
    assert (await person.client.post("/api/v1/auth/logout")).status_code == 204
    person.client.cookies.clear()
    assert (await person.client.post("/api/v1/auth/refresh", headers=old)).status_code == 401


async def test_refresh_needs_the_app_header(sign_up):
    person = await sign_up()
    del person.client.headers["X-Requested-With"]
    assert (await person.client.post("/api/v1/auth/refresh")).status_code == 403


async def test_expired_and_forged_tokens_are_refused(sign_up):
    person = await sign_up()
    now = datetime.now(UTC)
    claims = {"sub": person.id, "iss": "theekho-api", "aud": "theekho-web"}
    expired = jwt.encode(
        {**claims, "exp": now - timedelta(minutes=1)},
        "test-secret-test-secret-test-secret",
        algorithm="HS256",
    )
    forged = jwt.encode({**claims, "exp": now + timedelta(hours=1)}, "x" * 40, algorithm="HS256")
    for token in (expired, forged, "not-a-token"):
        headers = {"Authorization": f"Bearer {token}"}
        assert (await person.client.get("/api/v1/auth/me", headers=headers)).status_code == 401


async def test_many_sign_in_attempts_are_slowed_down(new_client):
    client = new_client()
    body = {"email": "target@example.com", "password": "guess"}
    codes = [(await client.post("/api/v1/auth/login", json=body)).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10
    assert codes[-1] == 429


async def test_errors_share_one_shape(new_client):
    response = await new_client().post("/api/v1/auth/register", json={"email": "nope", "x": 1})
    error = response.json()["error"]
    assert response.status_code == 422
    assert set(error) == {"code", "message", "fields", "request_id"}
    assert {"email", "password", "full_name", "x"} <= set(error["fields"])
    assert response.headers["x-request-id"] == error["request_id"]
