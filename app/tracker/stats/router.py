from fastapi import APIRouter
from tracker.auth.dependencies import CurrentUser
from tracker.stats.dependencies import StatsServiceDep
from tracker.stats.schema import Stats

router = APIRouter(prefix="/stats/api/v1", tags=["Stats"])


# Postulations per status are in GET /applications/api/v1/count
@router.get("/", status_code=200, response_model=Stats)
async def get_stats(user: CurrentUser, service: StatsServiceDep):
    return await service.get_stats(user)
