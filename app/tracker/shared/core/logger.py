import logging
import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "endpoint: %s | Method: %s | Status: 500 | Duration: %.4fs",
                request.url.path,
                request.method,
                time.perf_counter() - start,
            )
            raise

        logger.info(
            "endpoint: %s | Method: %s | Status: %s | Duration: %.4fs",
            request.url.path,
            request.method,
            response.status_code,
            time.perf_counter() - start,
        )
        return response
