from uuid import uuid4

import pytest
from sqlalchemy import select
from tracker.applications.models import Application, ApplicationStatus
from tracker.users.models import User

ME, OTHER = "me@example.com", "other@example.com"
URL = "/interviews/api/v1"
WHEN = "2026-12-10T15:00:00-03:00"


@pytest.fixture
async def Session(make_session_factory):
    Session = await make_session_factory()
    async with Session() as db:
        me = User(email=ME, hashed_password="x", is_verified=True)
        other = User(email=OTHER, hashed_password="x", is_verified=True)
        db.add_all([me, other])
        await db.flush()
        db.add_all(
            [
                Application(position="mine", link="https://x.com", user_id=me.id),
                Application(position="theirs", link="https://x.com", user_id=other.id),
                Application(
                    position="gone",
                    link="https://x.com",
                    user_id=me.id,
                    status=ApplicationStatus.DELETED,
                ),
            ]
        )
        await db.commit()
    return Session


async def _app_id(Session, position):
    async with Session() as db:
        return str(await db.scalar(select(Application.id).where(Application.position == position)))


async def test_crud_and_list(Session, client_as):
    mine = await _app_id(Session, "mine")
    async with client_as(Session, ME) as client:
        for when in ("2026-12-20T10:00:00-03:00", WHEN):
            created = await client.post(
                f"{URL}/", json={"application_id": mine, "scheduled_at": when}
            )
            assert (created.status_code, created.json()) == (201, {"msg": "Interview created"})

        listed = (await client.get(f"{URL}/application/{mine}")).json()
        assert [item["status"] for item in listed] == ["scheduled", "scheduled"]
        assert listed[0]["scheduled_at"] < listed[1]["scheduled_at"]  # oldest first

        url = f"{URL}/{listed[0]['id']}"
        updated = await client.patch(url, json={"status": "completed", "scheduled_at": None})
        assert (updated.status_code, updated.json()) == (200, {"msg": "Interview updated"})

        detail = (await client.get(url)).json()["interview"]
        assert detail["status"] == "completed"
        assert detail["scheduled_at"] == listed[0]["scheduled_at"]  # null leaves it as is

        assert (await client.delete(url)).json() == {"msg": "Interview deleted"}
        assert (await client.get(url)).status_code == 404
        assert len((await client.get(f"{URL}/application/{mine}")).json()) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"scheduled_at": "2026-12-10T15:00:00"},  # no timezone
        {"scheduled_at": WHEN, "status": "moon"},
    ],
)
async def test_create_rejects_bad_input(Session, client_as, body):
    mine = await _app_id(Session, "mine")
    async with client_as(Session, ME) as client:
        response = await client.post(f"{URL}/", json={"application_id": mine, **body})
    assert response.status_code == 422


@pytest.mark.parametrize("position", ["theirs", "gone", None])
async def test_cannot_use_foreign_deleted_or_missing_applications(Session, client_as, position):
    app_id = await _app_id(Session, position) if position else str(uuid4())
    async with client_as(Session, ME) as client:
        created = await client.post(
            f"{URL}/", json={"application_id": app_id, "scheduled_at": WHEN}
        )
        listed = await client.get(f"{URL}/application/{app_id}")
    assert (created.status_code, listed.status_code) == (404, 404)


async def test_someone_elses_interview_looks_missing(Session, client_as):
    theirs = await _app_id(Session, "theirs")
    async with client_as(Session, OTHER) as client:
        await client.post(f"{URL}/", json={"application_id": theirs, "scheduled_at": WHEN})
        their_id = (await client.get(f"{URL}/application/{theirs}")).json()[0]["id"]
    url = f"{URL}/{their_id}"

    async with client_as(Session, ME) as client:
        responses = [
            await client.get(url),
            await client.patch(url, json={"status": "cancelled"}),
            await client.delete(url),
        ]
        missing = await client.get(f"{URL}/{uuid4()}")

    for response in responses:
        assert (response.status_code, response.json()) == (404, missing.json())


async def test_list_all_mine(Session, client_as):
    mine, theirs = await _app_id(Session, "mine"), await _app_id(Session, "theirs")
    async with client_as(Session, OTHER) as client:
        await client.post(f"{URL}/", json={"application_id": theirs, "scheduled_at": WHEN})
    async with client_as(Session, ME) as client:
        await client.post(f"{URL}/", json={"application_id": mine, "scheduled_at": WHEN})
        response = await client.get(f"{URL}/")

    assert response.status_code == 200
    assert [(item["position"], item["application_id"]) for item in response.json()] == [
        ("mine", mine)
    ]
