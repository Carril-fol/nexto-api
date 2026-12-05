from datetime import UTC, date, datetime, timedelta

from tracker.applications.models import Application, ApplicationStatus, ApplicationStatusChange
from tracker.stats.repository import StatsRepository
from tracker.stats.service import StatsService
from tracker.users.models import User

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)  # a Thursday
DAY = timedelta(days=1)


async def test_stats(make_session_factory, client_as):
    Session = await make_session_factory()
    async with Session() as db:
        me = User(email="me@example.com", hashed_password="x", is_verified=True)
        other = User(email="other@example.com", hashed_password="x", is_verified=True)
        db.add_all([me, other])
        await db.flush()

        def app(user, created, status=ApplicationStatus.APPLIED):
            row = Application(
                position="p",
                link="https://x.com",
                user_id=user.id,
                status=status,
                created_at=created,
            )
            db.add(row)
            return row

        answered = app(me, NOW - 10 * DAY, ApplicationStatus.REJECTED)
        interviewed = app(me, NOW - 2 * DAY, ApplicationStatus.OFFER)
        app(me, NOW - DAY)  # no answer yet
        app(me, NOW - 100 * DAY, ApplicationStatus.WITHDRAWN)  # outside the 8 weeks
        deleted = app(me, NOW - DAY, ApplicationStatus.DELETED)
        theirs = app(other, NOW - DAY, ApplicationStatus.INTERVIEW)
        await db.flush()

        def change(row, status, at):
            db.add(ApplicationStatusChange(application_id=row.id, status=status, changed_at=at))

        change(answered, ApplicationStatus.REJECTED, NOW - 7 * DAY)  # 3 days after applying
        change(interviewed, ApplicationStatus.INTERVIEW, NOW - DAY)  # 1 day after
        change(interviewed, ApplicationStatus.OFFER, NOW)  # later responses don't count
        change(deleted, ApplicationStatus.INTERVIEW, NOW)
        change(theirs, ApplicationStatus.INTERVIEW, NOW)
        await db.commit()

    async with Session() as db:
        stats = await StatsService(StatsRepository(db)).get_stats(me, NOW)

    assert (stats.total, stats.responded, stats.response_rate) == (4, 2, 0.5)
    assert stats.avg_days_to_response == 2.0
    assert len(stats.weekly) == 8 and stats.weekly[-1].week_start == date(2026, 12, 7)
    assert [week.count for week in stats.weekly][-3:] == [0, 1, 2]

    async with client_as(Session, "me@example.com") as client:
        response = await client.get("/stats/api/v1/")
    assert response.status_code == 200 and response.json()["total"] == 4
