import re

import pytest
from fastapi_users.db import SQLAlchemyUserDatabase
from fastapi_users.password import PasswordHelper
from sqlalchemy import select
from tracker.auth import manager
from tracker.auth.oauth.models import OAuthAccount
from tracker.users.models import User

ME, TAKEN, NEW = "me@example.com", "taken@example.com", "new@example.com"
PASSWORD = "Actual123!"
URL = "/users/api/v1/me/email"


@pytest.fixture
async def Session(make_session_factory):
    Session = await make_session_factory()
    async with Session() as db:
        me = User(email=ME, hashed_password=PasswordHelper().hash(PASSWORD), is_verified=True)
        db.add_all([me, User(email=TAKEN, hashed_password="x", is_verified=True)])
        await db.flush()
        db.add(
            OAuthAccount(
                user_id=me.id,
                oauth_name="google",
                access_token="t",
                account_id="g-1",
                account_email=ME,
            )
        )
        await db.commit()
    return Session


@pytest.fixture
def outbox(monkeypatch):
    sent = []

    async def fake_send(subject, recipients, body):
        sent.append((recipients, body))

    monkeypatch.setattr(manager, "send_email", fake_send)
    return sent


async def _me(Session):
    async with Session() as db:
        stmt = select(User).where(User.email.in_([ME, NEW]))
        return (await db.execute(stmt)).unique().scalar_one()


async def test_change_email(Session, client_as, outbox):
    async with client_as(Session, ME) as client:
        for body, code in [
            ({"new_email": NEW, "current_password": "Mala123!"}, "CHANGE_EMAIL_BAD_PASSWORD"),
            (
                {"new_email": "ME@example.com", "current_password": PASSWORD},
                "CHANGE_EMAIL_ALREADY_EXISTS",
            ),
            ({"new_email": TAKEN, "current_password": PASSWORD}, "CHANGE_EMAIL_ALREADY_EXISTS"),
        ]:
            response = await client.post(URL, json=body)
            assert (response.status_code, response.json()["detail"]) == (400, code)
        assert outbox == []

        response = await client.post(URL, json={"new_email": NEW, "current_password": PASSWORD})
        assert response.status_code == 200
        assert [recipients for recipients, _ in outbox] == [[NEW], [ME]]
        assert (await _me(Session)).email == ME  # not changed until confirmed

        token = re.search(r"token=([^']+)", outbox[0][1]).group(1)
        confirm = await client.post(f"{URL}/confirm", json={"token": token})
        assert (confirm.status_code, confirm.json()) == (200, {"msg": "Email updated"})
        user = await _me(Session)
        assert (user.email, user.is_verified) == (NEW, True)
        assert [account.account_id for account in user.oauth_accounts] == ["g-1"]  # still linked

        again = await client.post(f"{URL}/confirm", json={"token": token})  # single use
        bad = await client.post(f"{URL}/confirm", json={"token": "nope"})
        assert again.json()["detail"] == bad.json()["detail"] == "CHANGE_EMAIL_BAD_TOKEN"

    # Google still reports the old email; the account is found by the Google account id
    async with Session() as db:
        auth = manager.AuthManager(SQLAlchemyUserDatabase(db, User, OAuthAccount))
        user = await auth.oauth_callback(
            "google", "new-token", "g-1", ME, associate_by_email=True, is_verified_by_default=True
        )
        assert user.email == NEW
        assert len((await db.execute(select(User))).unique().scalars().all()) == 2  # no new one


async def test_confirm_fails_if_email_was_taken_meanwhile(Session, client_as, outbox):
    async with client_as(Session, ME) as client:
        await client.post(URL, json={"new_email": NEW, "current_password": PASSWORD})
        async with Session() as db:
            db.add(User(email=NEW, hashed_password="x", is_verified=True))
            await db.commit()
        token = re.search(r"token=([^']+)", outbox[0][1]).group(1)
        response = await client.post(f"{URL}/confirm", json={"token": token})

    assert (response.status_code, response.json()["detail"]) == (400, "CHANGE_EMAIL_ALREADY_EXISTS")
