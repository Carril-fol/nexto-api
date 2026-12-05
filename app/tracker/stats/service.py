from datetime import UTC, datetime, timedelta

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

    async def get_stats(self, user: User, now: datetime | None = None) -> Stats:
        now = now or datetime.now(UTC)
        created = {id: _utc(at) for id, at in await self.repo.get_created_dates(user.id)}
        first_responses = {
            id: _utc(at) for id, at in await self.repo.get_first_responses(user.id) if id in created
        }

        days = [
            (answered - created[id]).total_seconds() / 86400
            for id, answered in first_responses.items()
        ]
        # Weeks start on Monday (UTC)
        this_week = now.date() - timedelta(days=now.weekday())
        starts = [this_week - timedelta(weeks=i) for i in reversed(range(WEEKS))]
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
