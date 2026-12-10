import httpx
from fastapi_users.db import SQLAlchemyUserDatabase
from sqlalchemy import select
from tracker.auth import manager
from tracker.auth.oauth import google
from tracker.auth.oauth.models import OAuthAccount
from tracker.users.models import User
from tracker.users.schema import UserCreate

EMAIL = "google@example.com"


async def _login(db, token: str):
    auth = manager.AuthManager(SQLAlchemyUserDatabase(db, User, OAuthAccount))
    return await auth.oauth_callback(
        "google",
        token,
        "g-42",
        EMAIL,
        expires_at=9999999999,
        refresh_token="refresh-" + token,
        associate_by_email=True,
        is_verified_by_default=True,
    )


async def test_google_tokens_are_never_stored(make_session_factory):
    Session = await make_session_factory()
    async with Session() as db:
        first = await _login(db, "first")  # creates the user
        again = await _login(db, "second")  # finds it by Google account id
        await db.commit()

        accounts = (await db.execute(select(OAuthAccount))).scalars().all()

    assert first.id == again.id
    assert [(a.account_id, a.access_token, a.refresh_token, a.expires_at) for a in accounts] == [
        ("g-42", None, None, None)
    ]


async def test_emails_are_stored_lowercase(make_session_factory, monkeypatch):
    sent_to = []

    async def no_mail(subject, recipients, body):
        sent_to.extend(recipients)

    monkeypatch.setattr(manager, "send_email", no_mail)
    Session = await make_session_factory()
    async with Session() as db:
        auth = manager.AuthManager(SQLAlchemyUserDatabase(db, User, OAuthAccount))
        registered = await auth.create(
            UserCreate(
                email="Ana.Perez@Example.com",
                password="Clave123!x",
                first_name="Ana",
                last_name="P",
            )
        )
        google = await auth.oauth_callback(
            "google",
            "t",
            "g-7",
            "Juan@GMAIL.com",
            associate_by_email=True,
            is_verified_by_default=True,
        )
        await auth.request_email_change(registered, "Nuevo@Example.COM")
        await db.commit()
        account = (await db.execute(select(OAuthAccount))).scalar_one()

    assert registered.email == "ana.perez@example.com"
    assert google.email == "juan@gmail.com"
    assert account.account_email == "juan@gmail.com"
    assert "nuevo@example.com" in sent_to  # the change-email link goes to the lowercased one


async def test_google_name_fills_only_empty_fields(make_session_factory, google_names):
    Session = await make_session_factory()
    async with Session() as db:
        google_names.value = (" Ana ", "Pérez")
        new = await _login(db, "t")  # new account: takes Google's name
        assert (new.first_name, new.last_name) == ("Ana", "Pérez")

        new.first_name, new.last_name = "Anita", None  # edited in Configuración
        google_names.value = ("Otra", "Persona")
        again = await _login(db, "t")
        assert (again.first_name, again.last_name) == ("Anita", "Persona")

        again.last_name = None
        google_names.value = RuntimeError("Google down")
        failing = await _login(db, "t")  # still logs in
        assert (failing.first_name, failing.last_name) == ("Anita", None)


async def test_get_google_names_reads_the_primary_name(monkeypatch):
    seen = {}

    def people_api(request: httpx.Request):
        seen["auth"] = request.headers["authorization"]
        seen["fields"] = request.url.params["personFields"]
        return httpx.Response(
            200,
            json={
                "names": [
                    {"givenName": "Alias", "metadata": {"primary": False}},
                    {"givenName": "Ana", "familyName": "Pérez", "metadata": {"primary": True}},
                ]
            },
        )

    monkeypatch.setattr(
        google.google_oauth_client,
        "get_httpx_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(people_api)),
    )
    assert await google.get_google_names("tok") == ("Ana", "Pérez")
    assert seen == {"auth": "Bearer tok", "fields": "names"}
