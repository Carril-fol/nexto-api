from datetime import UTC, datetime
from uuid import uuid4

import pytest
from conftest import OLD
from tracker.curriculums import cleanup
from tracker.curriculums.models import Curriculum

KNOWN = "user/known.pdf"
ORPHAN = "user/orphan.pdf"
FRESH = "user/fresh.pdf"


def test_find_orphans_skips_known_and_fresh_files():
    now = datetime.now(UTC)
    objects = [
        {"Key": KNOWN, "LastModified": OLD},
        {"Key": ORPHAN, "LastModified": OLD},
        {"Key": FRESH, "LastModified": now},  # upload whose commit may still be running
    ]
    assert cleanup.find_orphans(objects, {KNOWN}, now) == [ORPHAN]


@pytest.fixture
async def setup(make_session_factory, bucket, monkeypatch):
    Session = await make_session_factory()
    async with Session() as db:
        db.add(Curriculum(file_key=KNOWN, name="cv", user_id=uuid4()))
        await db.commit()
    monkeypatch.setattr(cleanup, "AsyncSessionLocal", Session)
    bucket.update({KNOWN: OLD, ORPHAN: OLD, FRESH: datetime.now(UTC)})
    return Session


async def test_dry_run_deletes_nothing(setup, bucket):
    assert await cleanup.cleanup(delete=False) == [ORPHAN]
    assert set(bucket) == {KNOWN, ORPHAN, FRESH}


async def test_delete_removes_only_orphans(setup, bucket):
    assert await cleanup.cleanup(delete=True) == [ORPHAN]
    assert set(bucket) == {KNOWN, FRESH}


async def test_refuses_to_wipe_bucket_when_db_looks_empty(setup, bucket):
    # e.g. DATABASE_URL pointing to an empty database
    async with setup() as db:
        await db.execute(Curriculum.__table__.delete())
        await db.commit()
    del bucket[FRESH]

    with pytest.raises(RuntimeError):
        await cleanup.cleanup(delete=True)
    assert set(bucket) == {KNOWN, ORPHAN}
