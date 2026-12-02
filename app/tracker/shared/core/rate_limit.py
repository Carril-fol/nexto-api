from fastapi import Depends, Request, Response
from fastapi_limiter.depends import RateLimiter
from pyrate_limiter import (
    BucketFactory,
    Duration,
    InMemoryBucket,
    Limiter,
    MonotonicClock,
    Rate,
    RateItem,
)

MAX_IDLE_BUCKETS = 10_000


async def client_ip_identifier(request: Request) -> str:
    # The library default trusts the raw X-Forwarded-For header, which any client can spoof
    # to dodge the limit. request.client already comes resolved by uvicorn's proxy_headers.
    host = request.client.host if request.client else "unknown"
    return f"{host}:{request.scope['path']}"


class PerKeyBucketFactory(BucketFactory):
    # pyrate's default Limiter shares ONE bucket across every key, so the limit would be global:
    # one client could lock everyone out of login. This keeps a bucket per IP + path instead.
    # shortcut: in-memory and per process; move to RedisBucket with several workers or replicas.
    def __init__(self, rate: Rate):
        self.rates = [rate]
        self.clock = MonotonicClock()  # same clock InMemoryBucket uses to expire items
        self.buckets: dict[str, InMemoryBucket] = {}

    def wrap_item(self, name: str, weight: int = 1) -> RateItem:
        return RateItem(name, self.clock.now(), weight=weight)

    def get(self, item: RateItem) -> InMemoryBucket:
        if item.name not in self.buckets:
            if len(self.buckets) >= MAX_IDLE_BUCKETS:
                self._drop_empty_buckets()
            self.buckets[item.name] = self.create(InMemoryBucket, self.rates)
        return self.buckets[item.name]

    def _drop_empty_buckets(self) -> None:
        for key, bucket in list(self.buckets.items()):
            if bucket.count() == 0:
                self.dispose(bucket)
                del self.buckets[key]


class PathRateLimiter(RateLimiter):
    # fastapi-limiter 0.2 scans app.routes expecting a .path on each one, which crashes with
    # FastAPI's included routers. The identifier already holds the path, so skip that scan.
    async def __call__(self, request: Request, response: Response):
        key = await self.identifier(request)
        if not await self.limiter.try_acquire_async(key, blocking=self.blocking):
            return await self.callback(request, response)


def rate_limit(times: int, minutes: int = 1):
    limiter = Limiter(PerKeyBucketFactory(Rate(times, Duration.MINUTE * minutes)))
    return Depends(PathRateLimiter(limiter=limiter, identifier=client_ip_identifier))
