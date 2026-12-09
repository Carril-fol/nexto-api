from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from httpx_oauth.integrations.fastapi import OAuth2AuthorizeCallbackError
from tracker.applications.router import router as applications_router
from tracker.auth.oauth.router import router as oauth_router
from tracker.auth.router import router as auth_router
from tracker.curriculums.router import router as curriculums_router
from tracker.interviews.router import router as interviews_router
from tracker.shared.core.body_limit import BodySizeLimitMiddleware
from tracker.shared.core.config import settings
from tracker.shared.core.logger import LoggingMiddleware
from tracker.shared.errors import DomainError
from tracker.stats.router import router as stats_router
from tracker.users.router import router as users_router

# No Swagger/ReDoc/OpenAPI schema in production
docs_enabled = settings.ENV == "development"
app = FastAPI(
    docs_url="/docs" if docs_enabled else None,
    redoc_url="/redoc" if docs_enabled else None,
    openapi_url="/openapi.json" if docs_enabled else None,
)

# Added first so it sits inside CORS: the browser can still read the 413
app.add_middleware(BodySizeLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
    allow_headers=["*"],
)
app.add_middleware(LoggingMiddleware)


# The API only answers JSON: nothing in it should run scripts, load resources or be framed
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    # Swagger (dev only) loads its UI from a CDN
    if not request.url.path.startswith(("/docs", "/redoc")):
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    return response


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(OAuth2AuthorizeCallbackError)
async def oauth_callback_error_handler(request: Request, exc: OAuth2AuthorizeCallbackError):
    # httpx-oauth reports Google rejecting an invalid/expired/reused code as 500
    if exc.response is not None and exc.response.is_client_error:
        return JSONResponse(status_code=400, content={"detail": "OAUTH_INVALID_CODE"})
    return await http_exception_handler(request, exc)


# Liveness only: skips the DB so a Neon hiccup doesn't get the container restarted
@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "ok"}


app.include_router(applications_router)
app.include_router(auth_router)
app.include_router(oauth_router)
app.include_router(curriculums_router)
app.include_router(interviews_router)
app.include_router(stats_router)
app.include_router(users_router)
