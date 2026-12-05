from datetime import date

from pydantic import BaseModel


class WeeklyCount(BaseModel):
    week_start: date  # Monday
    count: int


class Stats(BaseModel):
    total: int
    responded: int
    response_rate: float  # 0 to 1
    avg_days_to_response: float | None
    weekly: list[WeeklyCount]  # oldest first
