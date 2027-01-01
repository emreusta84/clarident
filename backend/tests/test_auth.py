import pytest

from app.core.security import create_token

REGISTER = {
    "email": "Yeni.Hasta@Example.com",
    "password": "correct-horse",
    "full_name": "Yeni Hasta",
    "role": "patient",
}


async def test_register_returns_tokens_and_creates_profile(client):
    response = await client.post("/api/v1/auth/register", json=REGISTER)
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == "yeni.hasta@example.com"
    assert body["user"]["role"] == "patient"
    assert body["user"]["created_at"].endswith("Z")

    headers = {"Authorization": f"Bearer {body['access_token']}"}
    profile = await client.get("/api/v1/patients/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["budget_tier"] == "standard"


async def test_register_rejects_duplicate_email(client):
    await client.post("/api/v1/auth/register", json=REGISTER)
    response = await client.post("/api/v1/auth/register", json=REGISTER)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "email_taken"


@pytest.mark.parametrize("field,value", [("password", "short"), ("email", "not-an-email")])
async def test_register_validates_input(client, field, value):
    response = await client.post("/api/v1/auth/register", json={**REGISTER, field: value})
    assert response.status_code == 422


async def test_login_rejects_wrong_password(client):
    await client.post("/api/v1/auth/register", json=REGISTER)
    response = await client.post(
        "/api/v1/auth/login", json={"email": REGISTER["email"], "password": "wrong-password"}
    )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "invalid_credentials"


async def test_refresh_issues_a_usable_access_token(client):
    registered = (await client.post("/api/v1/auth/register", json=REGISTER)).json()
    refreshed = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": registered["refresh_token"]}
    )
    assert refreshed.status_code == 200

    me = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["id"] == registered["user"]["id"]


async def test_refresh_token_cannot_be_used_as_access_token(client):
    registered = (await client.post("/api/v1/auth/register", json=REGISTER)).json()
    response = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {registered['refresh_token']}"}
    )
    assert response.status_code == 401

    response = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": registered["access_token"]}
    )
    assert response.status_code == 401


async def test_protected_routes_require_a_token(client):
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    garbage = {"Authorization": "Bearer not.a.jwt"}
    assert (await client.get("/api/v1/auth/me", headers=garbage)).status_code == 401


async def test_token_for_deleted_user_is_rejected(client):
    import uuid

    headers = {"Authorization": f"Bearer {create_token(uuid.uuid4(), 'access')}"}
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401


async def test_role_separation(client, login):
    dentist = await login("klinik01@clarident.app")
    assert (await client.get("/api/v1/patients/me", headers=dentist)).status_code == 403
    assert (await client.get("/api/v1/clinics/me", headers=dentist)).status_code == 200
