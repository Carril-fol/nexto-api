import pytest
from tracker.curriculums import service as curriculums_service
from tracker.shared.core.body_limit import MAX_BODY_BYTES
from tracker.users.models import User

ME = "me@example.com"
UPLOAD = "/curriculums/api/v1/"
BIG_PDF = b"%PDF" + b"0" * (7 * 1024 * 1024)
MB = 1024 * 1024


@pytest.fixture
async def Session(make_session_factory):
    Session = await make_session_factory()
    async with Session() as db:
        db.add(User(email=ME, hashed_password="x", is_verified=True))
        await db.commit()
    return Session


@pytest.fixture
def uploads(monkeypatch):
    keys = []

    async def upload_file(key, body, content_type):
        keys.append(key)

    monkeypatch.setattr(curriculums_service, "upload_file", upload_file)
    return keys


async def test_declared_oversized_body_is_rejected(Session, client_as, uploads):
    async with client_as(Session, ME) as client:
        response = await client.post(
            UPLOAD, files={"file": ("cv.pdf", BIG_PDF, "application/pdf")}, data={"name": "CV"}
        )

    assert response.status_code == 413
    assert uploads == []


async def test_chunked_oversized_body_is_cut_while_streaming(Session, client_as, uploads):
    sent = 0

    async def chunks():
        # No Content-Length: the middleware has to count bytes as they arrive
        nonlocal sent
        yield (
            b"--x\r\n"
            b'Content-Disposition: form-data; name="file"; filename="cv.pdf"\r\n'
            b"Content-Type: application/pdf\r\n\r\n%PDF"
        )
        for _ in range(20):
            sent += 1
            yield b"0" * MB

    async with client_as(Session, ME) as client:
        response = await client.post(
            UPLOAD, content=chunks(), headers={"Content-Type": "multipart/form-data; boundary=x"}
        )

    assert response.status_code == 413
    assert sent * MB <= MAX_BODY_BYTES + MB  # stopped right after the limit, not at 20 MB
    assert uploads == []


async def test_normal_upload_still_works(Session, client_as, uploads):
    async with client_as(Session, ME) as client:
        response = await client.post(
            UPLOAD,
            files={"file": ("cv.pdf", b"%PDF-1.7 small", "application/pdf")},
            data={"name": "CV"},
        )

    assert response.status_code == 201
    assert len(uploads) == 1
