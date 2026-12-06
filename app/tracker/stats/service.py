from datetime import UTC, datetime, timedelta
from uuid import UUID

from tracker.stats.repository import StatsRepository
from tracker.stats.schema import Stats, WeeklyCount
from tracker.users.models import User

WEEKS = 8


def _utc(moment: datetime) -> datetime:
    # SQLite drops the offset; Postgres keeps it
    return moment.replace(tzinfo=moment.tzinfo or UTC)


class StatsService:
    def __init__(self, repo: StatsRepository):
        self.repo = repo

    async def _created_dates(self, user: User) -> dict[UUID, datetime]:
        created = {}
        for id, at in await self.repo.get_created_dates(user.id):
            utc_at = _utc(at)
            created[id] = utc_at
        return created

    async def _first_responses(self, user: User) -> dict[UUID, datetime]:
        first_responses = {}
        for id, at in await self.repo.get_first_responses(user.id):
            utc_at = _utc(at)
            first_responses[id] = utc_at
        return first_responses

    async def get_stats(self, user: User, now: datetime | None = None) -> Stats:
        now = now or datetime.now(UTC)
        created = await self._created_dates(user)
        first_responses = await self._first_responses(user)

        days = []
        for id, answered in first_responses.items():
            day = answered - created[id]
            days.append(day.total_seconds() / 86400)  # convert seconds to days

        this_week = now.date() - timedelta(days=now.weekday())

        starts = []
        for i in reversed(range(WEEKS)):
            week_start = this_week - timedelta(weeks=i)
            starts.append(week_start)

        counts = dict.fromkeys(starts, 0)
        for at in created.values():
            week = at.date() - timedelta(days=at.weekday())
            if week in counts:
                counts[week] += 1

        return Stats(
            total=len(created),
            responded=len(first_responses),
            response_rate=round(len(first_responses) / len(created), 3) if created else 0,
            avg_days_to_response=round(sum(days) / len(days), 1) if days else None,
            weekly=[WeeklyCount(week_start=start, count=count) for start, count in counts.items()],
        )
