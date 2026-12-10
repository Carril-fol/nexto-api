from datetime import UTC, date, datetime, timedelta, timezone
from io import BytesIO
from uuid import uuid4

import pytest
from openpyxl import load_workbook
from sqlalchemy import select
from tracker.applications.helper import build_applications_xlsx
from tracker.applications.models import Application, ApplicationPriority, ApplicationStatus
from tracker.curriculums.models import Curriculum
from tracker.users.models import User

ME, OTHER = "me@example.com", "other@example.com"
APPS = "/applications/api/v1"
LINK = "https://example.com/job"


@pytest.fixture
async def Session(make_session_factory):
    Session = await make_session_factory()
    me = User(email=ME, hashed_password="x", is_verified=True)
    other = User(email=OTHER, hashed_password="x", is_verified=True)
    async with Session() as db:
        db.add_all([me, other])
        await db.flush()
        db.add_all(
            [
                Application(position="Frontend Dev", company="Acme", link=LINK, user_id=me.id),
                Application(
                    position="Backend Dev",
                    company="Globex",
                    link=LINK,
                    user_id=me.id,
                    status=ApplicationStatus.INTERVIEW,
                ),
                Application(
                    position="Frontend Lead",
                    company="Initech",
                    link=LINK,
                    user_id=me.id,
                    status=ApplicationStatus.DELETED,
                ),
                Application(position="Frontend Dev", company="Acme", link=LINK, user_id=other.id),
                Curriculum(file_key="k", name="cv", user_id=other.id),
            ]
        )
        await db.commit()
    return Session


async def _other_ids(Session):
    async with Session() as db:
        other_id = await db.scalar(select(User.id).where(User.email == OTHER))
        app_id = await db.scalar(select(Application.id).where(Application.user_id == other_id))
        cv_id = await db.scalar(select(Curriculum.id))
    return app_id, cv_id


async def test_someone_elses_resources_look_like_missing_ones(Session, client_as):
    app_id, cv_id = await _other_ids(Session)
    async with client_as(Session, ME) as client:
        missing = await client.get(f"{APPS}/{uuid4()}")
        responses = [
            await client.get(f"{APPS}/{app_id}"),
            await client.patch(f"{APPS}/{app_id}", json={"position": "hacked"}),
            await client.delete(f"{APPS}/{app_id}"),
        ]
        cv_missing = await client.get(f"/curriculums/api/v1/{uuid4()}/download")
        cv_other = await client.get(f"/curriculums/api/v1/{cv_id}/download")
        cv_delete = await client.delete(f"/curriculums/api/v1/{cv_id}")

    assert missing.status_code == 404
    for response in responses:
        assert (response.status_code, response.json()) == (404, missing.json())
    assert cv_missing.status_code == 404
    for response in (cv_other, cv_delete):
        assert (response.status_code, response.json()) == (404, cv_missing.json())


@pytest.mark.parametrize(
    ("params", "positions"),
    [
        ({}, {"Frontend Dev", "Backend Dev"}),
        ({"q": "front"}, {"Frontend Dev"}),  # skips the deleted "Frontend Lead" and other users
        ({"q": "GLOBEX"}, {"Backend Dev"}),  # company, case-insensitive
        ({"status": "interview"}, {"Backend Dev"}),
        ({"q": "front", "status": "interview"}, set()),
        ({"status": "deleted"}, set()),
    ],
)
async def test_list_filters(Session, client_as, params, positions):
    async with client_as(Session, ME) as client:
        response = await client.get(f"{APPS}/", params=params)

    assert response.status_code == 200
    body = response.json()
    assert {item["position"] for item in body["items"]} == positions
    assert body["total"] == len(positions)


@pytest.mark.parametrize("params", [{"status": "nope"}, {"q": "x" * 201}])
async def test_list_rejects_bad_filters(Session, client_as, params):
    async with client_as(Session, ME) as client:
        response = await client.get(f"{APPS}/", params=params)
    assert response.status_code == 422


async def test_extra_fields_are_saved_returned_and_cleared(Session, client_as):
    extra = {
        "salary": "USD 2000",
        "modality": "remote",
        "source": "LinkedIn",
        "recruiter": "Ana",
        "priority": "favorite",
    }
    async with client_as(Session, ME) as client:
        created = await client.post(f"{APPS}/", json={"position": "QA", "link": LINK, **extra})
        item = (await client.get(f"{APPS}/", params={"q": "QA"})).json()["items"][0]
        assert created.status_code == 201
        assert {key: item[key] for key in extra} == extra

        url = f"{APPS}/{item['id']}"
        await client.patch(url, json={"salary": None, "modality": None, "priority": None})
        saved = (await client.get(url)).json()["application"]
        assert (saved["salary"], saved["modality"], saved["source"]) == (None, None, "LinkedIn")
        assert saved["priority"] is None
        assert (await client.patch(url, json={"modality": "moon"})).status_code == 422
        assert (await client.patch(url, json={"priority": "urgent"})).status_code == 422


async def _sorter_session(make_session_factory):
    Session = await make_session_factory()
    sorter = User(email="sorter@example.com", hashed_password="x", is_verified=True)
    rows = [  # position, company, status, priority, created day, updated day
        ("A", "Zeta", ApplicationStatus.OFFER, ApplicationPriority.HIGH, 1, 30),
        ("B", None, ApplicationStatus.APPLIED, None, 3, 20),
        ("C", "Acme", ApplicationStatus.INTERVIEW, ApplicationPriority.FAVORITE, 2, 10),
    ]
    async with Session() as db:
        db.add(sorter)
        await db.flush()
        for position, company, status, priority, created, updated in rows:
            db.add(
                Application(
                    position=position,
                    company=company,
                    status=status,
                    priority=priority,
                    link=LINK,
                    user_id=sorter.id,
                    created_at=datetime(2026, 1, created, tzinfo=UTC),
                    updated_at=datetime(2026, 1, updated, tzinfo=UTC),
                )
            )
        await db.commit()
    return Session


async def test_list_filter_priority(make_session_factory, client_as):
    Session = await _sorter_session(make_session_factory)
    async with client_as(Session, "sorter@example.com") as client:
        response = await client.get(f"{APPS}/", params={"priority": "high"})
        bad = await client.get(f"{APPS}/", params={"priority": "urgent"})

    assert [item["position"] for item in response.json()["items"]] == ["A"]
    assert bad.status_code == 422


@pytest.mark.parametrize(
    ("sort", "positions"),
    [
        (None, ["B", "C", "A"]),  # newest first by default
        ("newest", ["B", "C", "A"]),
        ("oldest", ["A", "C", "B"]),
        ("updated", ["A", "B", "C"]),
        ("company", ["C", "A", "B"]),  # no company goes last
        ("status", ["B", "C", "A"]),  # applied, interview, offer
        ("priority", ["C", "A", "B"]),  # favorite, high, none
    ],
)
async def test_list_sort(make_session_factory, client_as, sort, positions):
    Session = await _sorter_session(make_session_factory)
    params = {"sort": sort} if sort else {}
    async with client_as(Session, "sorter@example.com") as client:
        response = await client.get(f"{APPS}/", params=params)
        bad = await client.get(f"{APPS}/", params={"sort": "random"})

    assert [item["position"] for item in response.json()["items"]] == positions
    assert bad.status_code == 422


async def test_status_history(Session, client_as):
    app_id, _ = await _other_ids(Session)
    async with client_as(Session, ME) as client:
        await client.post(f"{APPS}/", json={"position": "History", "link": LINK})
        item = (await client.get(f"{APPS}/", params={"q": "History"})).json()["items"][0]
        url = f"{APPS}/{item['id']}"

        await client.patch(url, json={"status": "interview"})
        await client.patch(url, json={"status": "interview", "salary": "1"})  # same status: no row
        await client.patch(url, json={"company": "Acme"})  # no status: no row
        await client.patch(url, json={"status": "offer"})
        history = await client.get(f"{url}/history")

        foreign = await client.get(f"{APPS}/{app_id}/history")
        missing = await client.get(f"{APPS}/{uuid4()}/history")

    assert history.status_code == 200
    assert [change["status"] for change in history.json()] == ["applied", "interview", "offer"]
    assert (foreign.status_code, missing.status_code) == (404, 404)


def _rows(response):
    sheet = load_workbook(BytesIO(response.content)).active
    return [row[:3] for row in sheet.iter_rows(values_only=True)]


async def test_export_lists_only_my_filtered_applications(Session, client_as):
    async with client_as(Session, ME) as client:
        everything = await client.get(f"{APPS}/export", params={"sort": "company"})
        interviews = await client.get(f"{APPS}/export", params={"status": "interview"})
        assert (await client.get(f"{APPS}/export", params={"tz_offset": 9999})).status_code == 422

    assert everything.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert "postulaciones.xlsx" in everything.headers["content-disposition"]
    # Header, then mine sorted by company: not the deleted one, not the other user's
    assert _rows(everything) == [
        ("Puesto", "Empresa", "Estado"),
        ("Frontend Dev", "Acme", "Aplicado"),
        ("Backend Dev", "Globex", "Entrevista"),
    ]
    assert _rows(interviews)[1:] == [("Backend Dev", "Globex", "Entrevista")]


def test_export_sheet_dates_links_and_formulas():
    cv_id = uuid4()
    application = Application(
        position='=HYPERLINK("https://evil.example","click")',
        company="Acme",
        link=LINK,
        status="offer",
        priority="favorite",
        modality="remote",
        curriculum_id=cv_id,
        created_at=datetime(2026, 1, 1, 1, 0, tzinfo=UTC),
        updated_at=datetime(2026, 1, 2, 12, 0, tzinfo=UTC),
    )
    argentina = timezone(-timedelta(hours=3))
    content = build_applications_xlsx([application], {cv_id: "Mi CV"}, argentina)
    sheet = load_workbook(BytesIO(content)).active
    row = sheet[2]

    assert row[0].data_type == "s"  # kept as text, never run as a formula
    assert [c.value for c in row[2:5]] == ["Oferta", "Favorita", "Remoto"]
    assert row[8].hyperlink.target == LINK
    assert row[9].value == "Mi CV"
    # 01:00 UTC on Jan 1st is still Dec 31st in Argentina
    assert row[10].value.date() == date(2025, 12, 31)
    assert row[11].value.date() == date(2026, 1, 2)
    assert sheet.auto_filter.ref == "A1:L2"
