import pytest
from fastapi_users.password import PasswordHelper
from sqlalchemy import select
from tracker.users.models import User

EMAIL = "me@example.com"


@pytest.fixture
async def Session(make_session_factory):
    Session = await make_session_factory()
    async with Session() as db:
        db.add(User(email=EMAIL, hashed_password="x", is_verified=True, first_name="Ana"))
        await db.commit()
    return Session


async def test_get_me_returns_profile_without_secrets(Session, client_as):
    async with client_as(Session, EMAIL) as client:
        response = await client.get("/users/api/v1/me")

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == EMAIL and body["first_name"] == "Ana"
    assert "hashed_password" not in body


async def test_update_me_changes_names(Session, client_as):
    async with client_as(Session, EMAIL) as client:
        response = await client.patch(
            "/users/api/v1/me", json={"first_name": "  Juana ", "last_name": "Pérez"}
        )

    assert response.status_code == 200
    assert response.json()["first_name"] == "Juana"
    async with Session() as db:
        user = (await db.execute(select(User))).unique().scalar_one()
        assert (user.first_name, user.last_name) == ("Juana", "Pérez")


@pytest.mark.parametrize(
    "body",
    [
        {"first_name": " ", "last_name": "Pérez"},
        {"first_name": "a" * 101, "last_name": "Pérez"},
        {"first_name": "Ana"},
    ],
)
async def test_update_me_rejects_invalid_names(Session, client_as, body):
    async with client_as(Session, EMAIL) as client:
        response = await client.patch("/users/api/v1/me", json=body)
    assert response.status_code == 422


async def test_update_me_ignores_email_and_privileges(Session, client_as):
    body = {"first_name": "Ana", "last_name": "P", "email": "x@x.com", "is_superuser": True}
    async with client_as(Session, EMAIL) as client:
        response = await client.patch("/users/api/v1/me", json=body)

    assert response.status_code == 200
    async with Session() as db:
        user = (await db.execute(select(User))).unique().scalar_one()
        assert user.email == EMAIL and not user.is_superuser


CURRENT = "Actual123!"
NEW = "Nueva456?"


@pytest.fixture
async def PasswordSession(make_session_factory):
    Session = await make_session_factory()
    async with Session() as db:
        hashed = PasswordHelper().hash(CURRENT)
        db.add(User(email=EMAIL, hashed_password=hashed, is_verified=True))
        await db.commit()
    return Session


async def hashed_password(Session) -> str:
    async with Session() as db:
        return (await db.execute(select(User))).unique().scalar_one().hashed_password


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"current_password": "Mala123!", "new_password": NEW, "confirm_password": NEW}, 400),
        ({"current_password": CURRENT, "new_password": "corta", "confirm_password": "corta"}, 400),
        ({"current_password": CURRENT, "new_password": NEW, "confirm_password": "Otra789!"}, 422),
    ],
)
async def test_change_password_rejected(PasswordSession, client_as, body, expected):
    before = await hashed_password(PasswordSession)
    async with client_as(PasswordSession, EMAIL) as client:
        response = await client.post("/users/api/v1/me/password", json=body)

    assert response.status_code == expected
    assert await hashed_password(PasswordSession) == before


async def test_change_password(PasswordSession, client_as):
    body = {"current_password": CURRENT, "new_password": NEW, "confirm_password": NEW}
    async with client_as(PasswordSession, EMAIL) as client:
        response = await client.post("/users/api/v1/me/password", json=body)

    assert response.status_code == 200
    assert response.json() == {"msg": "Password updated"}
    assert "tracker_auth=" in response.headers["set-cookie"]  # fresh session for this browser
    verified, _ = PasswordHelper().verify_and_update(NEW, await hashed_password(PasswordSession))
    assert verified


async def test_responses_carry_security_headers(Session, client_as):
    async with client_as(Session, EMAIL) as client:
        response = await client.get("/health")

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Content-Security-Policy"].startswith("default-src 'none'")
